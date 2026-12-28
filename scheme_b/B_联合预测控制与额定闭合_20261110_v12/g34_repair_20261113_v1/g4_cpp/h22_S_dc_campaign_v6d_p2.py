"""Develop and calibrate the paired H22 policies on the registered D/C tasks (V6d-Full-10A + v6d_p2 phase-averaged tangent)."""
from dataclasses import replace
from pathlib import Path
import struct
import time

import numpy as np

from g4_backend import model_from_dict
from g4_cpp_common import guard, read, utc, write_new
from g4_dc_exogenous import load_profile, realize_actual
from g4_native_queue_runner_v3 import atomic_snapshot, available_to_start, check_sources, live_resources, source
from g4_signed_cycle_run_v1 import SignedCycleBackend
from h22_S_closedloop_ports_v6d_p2 import (
    V1_OBSERVED_FAILURE,
    build_contact_cache,
    canonical_hash,
    contact_torques,
    qualify,
)
from h22_S_fast_contact_actor_v1 import FastH22ContactActor
from h22_S_nominal_binding_v1 import ContactNominalSpec, NEW, OUT as NOMINAL, TASKS
from h22_S_observed_development_v6d_p2 import ACTORS, OUT as OBSERVED, POLICIES, run_one


OUT = NEW / "S_release/H22_D_C_campaign_v1"
DEVELOPMENT = OUT / "development_selection.json"
CALIBRATION = OUT / "calibration_envelope.json"
PROGRESS = NEW / "logs/S_dc_campaign_live_v1.json"
NOMINAL_THERMAL = NEW / "thermal/h22_S_signed_conditional_duty_v1.json"
BRANCH_PEAK_THRESHOLD_NM = 80000.
WAITABLE = {
    "PHYSICAL_RAM_HEADROOM_BELOW_3_GIB", "NON_QUEUE_MATLAB_OR_AEDT_PRESENT",
    "C_FREE_SPACE_DROPPED_BY_MORE_THAN_1_GIB", "C_PAGEFILE_GREW_SINCE_QUEUE_PREFLIGHT",
    "E_FREE_SPACE_BELOW_30_GIB",
}


def wait_slot(baseline, stage):
    while True:
        resources = live_resources()
        why, _ = available_to_start(resources, baseline, [])
        if not why:
            return
        if why not in WAITABLE:
            raise RuntimeError(why)
        atomic_snapshot(PROGRESS, dict(
            utc=utc(), status="waiting_for_resources", stage=stage, reason=why,
            physical_free_GiB=resources["physical_free_KiB"] / 1048576,
        ))
        time.sleep(30)


def assemble():
    guard()
    observed = read(OBSERVED / "observed_development_results.json")
    authority = qualify()
    assert observed["qualified_model"] == authority.sources and observed["total_attempts"] == 8
    assert observed["phase_averaged_nominal_tangent"] is True
    check_sources(row["result"] for row in observed["results"])
    if observed["completed"] != 8:
        raise RuntimeError("H22 observed runs found an unresolved numerical or field-domain failure")
    thermal = read(NOMINAL_THERMAL)
    assert thermal["dynamic_loss_score"] == authority.sources["dynamic_score"]
    assert thermal["conditional_S_thermal_screen_pass"]
    backend = SignedCycleBackend(authority.sources["backend"]["path"])
    original = read(NOMINAL)
    specs = {}
    for item in original["operating_sections"]:
        v = dict(item["nominal_spec"])
        v["motors"] = tuple(model_from_dict(m) for m in v["motors"])
        spec = ContactNominalSpec(**v)
        T = spec.PM_temperature_C
        cache = build_contact_cache(spec, authority, backend)
        dest = OUT / f"nominal_T{T:g}.json"
        if dest.exists():
            assert read(dest) == cache
        else:
            write_new(dest, cache)
        specs[T] = (spec, cache)
    return authority, backend, original, specs


def profiles(original, stage):
    file = original["verified_exogenous"]["verified"][stage]["signed_profiles"]
    check_sources([file])
    data = read(file["path"])
    assert data["stage"] == stage and data["schema"] == "B_G4_PRIVATE_EXOGENOUS_DC_AUDITED_V3"
    check_sources([data["protocol"], data["seed_registry"]])
    assert data["protocol"] == source(TASKS)
    return data["cases"]


def realized(spec, cache, profile, geometry):
    field_input = dict(gear=geometry, protocol=source(TASKS), profile=source(profile.metadata["path"]))
    key = canonical_hash(field_input)
    p, b, base = realize_actual(spec, cache["nominal_model_sha256"], profile, key)
    r = profile.metadata["transferred_ratios"]
    jg = geometry["pinion_reflected_at_rotor_kg_m2"]
    jb = geometry["ring_at_blade_kg_m2"]
    rotor = tuple((a - jg) * s + jg for a, s in zip(spec.rotor_J, r["rotor_J"], strict=True))
    blade = (spec.Jbeta - jb) * r["Jbeta"] + jb
    receipt = dict(
        original_ratio_realization=base, rotor_inertia_kg_m2=rotor, blade_inertia_kg_m2=blade,
        fixed_pinion_at_rotor_kg_m2=jg, fixed_ring_at_blade_kg_m2=jb,
    )
    return replace(p, rotor_J=rotor, Jbeta=blade, actual_realization_sha256=canonical_hash(receipt)), b


def excitation(profile, friction):
    with Path(profile.metadata["path"]).open("rb") as f:
        assert f.read(8) == b"G4TASK01"
        n, no, sub, index, cls = struct.unpack("<5I", f.read(20))
        dt, = struct.unpack("<d", f.read(8))
    assert (n, no, index, cls) == (60001, 6000, profile.metadata["index"], profile.metadata["source_class"])
    assert dt == .0001 and 1 <= sub <= 16
    return dict(friction=friction, substeps=sub, dt=dt, source_sha256=profile.metadata["sha256"])


def actor_profiles():
    r = {p["policy"]: p for p in read(ACTORS)["profiles"]}
    for policy in POLICIES:
        assert r[policy]["actual_exit_code"] == 0 and source(r[policy]["dll"])["sha256"] == r[policy]["sha256"]
    return r


def trial(stage, task, profile, scale, policy, actor_set, spec, cache, model, friction, authority, backend, baseline, *, completed_count=None, total_count=None):
    folder = OUT / stage / f"{task.task_id}_{policy}_gain_{scale:.2f}"
    end = folder / "result.json"
    exported = excitation(profile, friction)
    meta = dict(scenario=profile.metadata["scenario"], w3_eval_limit_Nm=BRANCH_PEAK_THRESHOLD_NM)
    key = canonical_hash(dict(
        protocol=source(TASKS), phase=stage, policy=policy, scale=scale,
        trial_implementation=source(Path(__file__)),
        controller_source=source(Path(__file__).with_name("h22_S_fast_contact_actor_v1.py")),
        run_source=source(Path(__file__).with_name("h22_S_observed_development_v6d_p2.py")),
        phase_averaged_nominal_tangent=True,
    ))
    actor = FastH22ContactActor(
        spec, cache, backend, actor_set[policy]["dll"], policy, gain_scale=scale,
        tuning_budget_sha256=key, retain_history=False, nominal_losses=(authority.loss_spec,) * 3,
    )
    try:
        if end.is_file():
            q = read(end)
            assert q["actor"] == actor.provenance() and q["actual_realization"] == model.actual_realization_sha256
            assert q["task_sha256"] == task.content_sha256 and q["stage"] == stage
            check_sources(q["output"].values())
        else:
            wait_slot(baseline, stage)
            snap = dict(
                utc=utc(), status="running", stage=stage, task=task.task_id,
                policy=policy, gain_scale=scale,
            )
            if completed_count is not None and total_count is not None:
                snap["completed"] = completed_count
                snap["total"] = total_count
            atomic_snapshot(PROGRESS, snap)
            q = run_one(
                task, exported, model, actor, authority, spec, meta, folder,
                retain_forecasts=stage != "development", signed_torque_trace=False, stage=stage,
            )
    finally:
        actor.close()
    return q, source(end)


def forecast_error(trajectory, model, spec):
    observations = np.load(trajectory["output"]["state"]["path"], allow_pickle=False)
    prediction = np.load(trajectory["output"]["outer_forecast_and_checks"]["path"], allow_pickle=False)
    assert prediction.shape == (6000, 18) and observations.shape == (60001, 14)
    assert np.isfinite(prediction).all()
    torques = contact_torques(
        observations, np.asarray(model.k), np.asarray(model.c), np.asarray(model.N),
        np.asarray(spec.contact_half_gap_rad),
    )
    absolute = []
    for j, h in enumerate(trajectory["prediction_nodes_s"]):
        indexes = 10 * np.arange(len(prediction)) + round(h / .0001)
        usable = indexes < len(torques)
        absolute.append(np.max(np.abs(torques[indexes[usable]] - prediction[usable, 3 * j:3 * (j + 1)]), axis=0))
    return np.asarray(absolute)


def training_rank(rows):
    valid = [r["metrics"] for r in rows if r["completed"]]
    bad = len(rows) - len(valid)
    if bad:
        return dict(numerical_or_domain_failures=bad, eligible=False)
    heavy = [r["metrics"]["tau_peak_Nm"] for r in rows if r["heavy"]]
    assert heavy
    return dict(
        numerical_or_domain_failures=0, eligible=True,
        physics_or_tracking_failures=sum(r["failure"] for r in valid),
        tracking_failures=sum(r["tracking_failure"] for r in valid),
        heavy_mean_peak_Nm=float(np.mean(heavy)),
        all_mean_RMSE_deg=float(np.mean([r["angle_rmse_deg"] for r in valid])),
    )


def select(choices):
    usable = [(rank, scale) for scale, rank in choices.items() if rank["eligible"]]
    if not usable:
        return None
    _, scale = min(usable, key=lambda x: (
        x[0]["physics_or_tracking_failures"], x[0]["tracking_failures"],
        x[0]["heavy_mean_peak_Nm"], x[0]["all_mean_RMSE_deg"], x[1],
    ))
    return scale


def run():
    guard()
    OUT.mkdir(exist_ok=True)
    authority, backend, original, caches = assemble()
    actors = actor_profiles()
    baseline = live_resources()
    protocol = read(TASKS)
    scales = tuple(protocol["tuning"]["gain_scales"])
    assert scales == (.8, 1., 1.2)
    sizes = {
        k: protocol[k]["count"] if k == "calibration" else protocol["tuning"]["shared_development_tasks"]
        for k in ("development", "calibration")
    }
    if not DEVELOPMENT.exists():
        dc_iteration("development", sizes["development"], scales, authority, backend, original, caches, actors, baseline)
    d = read(DEVELOPMENT)
    assert d["qualified_model"] == authority.sources and d["trials"] == 384
    check_sources(row["result"] for row in d["records"])
    if any(scale is None for scale in d["selected"].values()):
        raise RuntimeError("D-only trials did not yield a numerical-domain-valid policy for each side")
    if not CALIBRATION.exists():
        dc_iteration("calibration", sizes["calibration"], d["selected"], authority, backend, original, caches, actors, baseline)
    c = read(CALIBRATION)
    assert c["development_freeze"] == source(DEVELOPMENT) and c["qualified_model"] == authority.sources
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), status="complete" if c["all_numerically_complete"] else "calibration_failed",
        stage="calibration", development=source(DEVELOPMENT), calibration=source(CALIBRATION),
    ))
    guard()
    if not c["all_numerically_complete"]:
        raise RuntimeError("C calibration contains a numerical or domain failure")


def dc_iteration(stage, count, settings, authority, backend, original, caches, actors, baseline):
    rows = profiles(original, stage)
    assert len(rows) == count
    geometry = original["gear_sources"]
    records = []
    envelopes = {p: np.zeros((5, 3)) for p in POLICIES}
    total_expected = 384 if stage == "development" else 96
    for ref in rows:
        check_sources([ref["metadata"], ref["raw"]])
        prof = load_profile(ref["metadata"]["path"])
        for T, (spec, cache) in sorted(caches.items()):
            task = prof.task_at_temperature(T)
            model, b = realized(spec, cache, prof, geometry)
            for policy in POLICIES:
                alternatives = settings if stage == "development" else (settings[policy],)
                for scale in alternatives:
                    result, receipt = trial(
                        stage, task, prof, scale, policy, actors, spec, cache, model, b, authority, backend, baseline,
                        completed_count=len(records), total_count=total_expected,
                    )
                    row = dict(
                        task=task.task_id, source_case=ref["case_id"], T_C=T, policy=policy, gain_scale=scale,
                        heavy=prof.metadata["original_predeclared_heavy"], completed=result["completed"],
                        metrics=result.get("metrics"), result=receipt,
                    )
                    records.append(row)
                    if stage == "calibration" and result["completed"]:
                        e = forecast_error(result, model, spec)
                        envelopes[policy] = np.maximum(envelopes[policy], e)
                    print("H22_ACTUAL_V6DP2", stage, len(records), total_expected, task.task_id, policy, scale, result["completed"], flush=True)
    authors = dict(
        utc=utc(), qualified_model=authority.sources,
        phase_averaged_nominal_tangent=True,
        observed_v2_phaseavg=source(OBSERVED / "observed_development_results.json"),
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        trials=len(records), records=records,
        eligible_for_future_review_only=True, independent_V_or_S_opened=False, G4_pass=False,
    )
    if stage == "development":
        rank = {
            p: {s: training_rank([r for r in records if r["policy"] == p and r["gain_scale"] == s]) for s in settings}
            for p in POLICIES
        }
        assert len(records) == 384
        write_new(DEVELOPMENT, dict(
            authors, ranking=rank, selected={p: select(v) for p, v in rank.items()},
            scope="D profiles only; both 40 C and 100 C; equal scale budget for both matched policies",
        ))
    else:
        assert len(records) == 96
        write_new(CALIBRATION, dict(
            authors, development_freeze=source(DEVELOPMENT),
            all_numerically_complete=all(r["completed"] for r in records), same_selected_scales=settings,
            error_envelope_Nm={p: e.tolist() for p, e in envelopes.items()},
            formula="Maximum observed absolute forecast error at each registered horizon and branch, "
                    "pooled over the independently generated C cases and both declared temperatures.",
            closed_loop_empirical_envelope_only=True, not_fed_to_frozen_actor=True,
        ))


if __name__ == "__main__":
    run()
