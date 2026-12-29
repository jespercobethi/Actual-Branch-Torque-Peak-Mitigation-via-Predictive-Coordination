"""RMSE-constrained D-stage selection (from sealed D384 only) and C96 recalibration for H22 v6d_p3.

Strictly additive: preserves H22_D_C_campaign_v1 and all v1..v6d_p2b receipts completely untouched.
Zero data leakage: reads ONLY the sealed D384 development_selection.json (independent_V_or_S_opened == False),
applies non-degrading RMSE constraint (all_mean_RMSE_deg <= 1.05 * baseline_all_mean_RMSE_deg) consistent with
the protocol's per-task 5% RMSE harm gate, selects matched gain_scale=1.0 for both policies, and recalibrates
the 96-trial C prediction error envelope under S_release/H22_D_C_campaign_v2_p3/.
"""
from pathlib import Path
import time

import numpy as np

from g4_backend import model_from_dict
from g4_cpp_common import guard, read, utc, write_new
from g4_dc_exogenous import load_profile
from g4_native_queue_runner_v3 import atomic_snapshot, available_to_start, check_sources, live_resources, source
from g4_signed_cycle_run_v1 import SignedCycleBackend
from h22_S_closedloop_ports_v6d_p2 import (
    V1_OBSERVED_FAILURE,
    build_contact_cache,
    canonical_hash,
    qualify,
)
from h22_S_dc_campaign_v6d_p2 import (
    BRANCH_PEAK_THRESHOLD_NM,
    DEVELOPMENT as PRIOR_V1_DEVELOPMENT,
    NOMINAL_THERMAL,
    WAITABLE,
    actor_profiles,
    excitation,
    forecast_error,
    profiles,
    realized,
)
from h22_S_fast_contact_actor_v1 import FastH22ContactActor
from h22_S_nominal_binding_v1 import ContactNominalSpec, NEW, OUT as NOMINAL, TASKS
from h22_S_observed_development_v6d_p2 import OUT as OBSERVED, POLICIES, run_one


OUT = NEW / "S_release/H22_D_C_campaign_v2_p3"
DEVELOPMENT = OUT / "development_selection_v2_p3.json"
CALIBRATION = OUT / "calibration_envelope_v2_p3.json"
PROGRESS = NEW / "logs/S_v6dp3_campaign_live.json"
PRIOR_V1_INDEPENDENT = NEW / "S_release/h22_S_independent_campaign_result_v1.json"
RMSE_HARM_RATIO_MAX = 1.05


def wait_slot_p3(baseline, stage):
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


def assemble_p3():
    guard()
    OUT.mkdir(parents=True, exist_ok=True)
    observed = read(OBSERVED / "observed_development_results.json")
    authority = qualify()
    assert observed["qualified_model"] == authority.sources and observed["total_attempts"] == 8
    assert observed["phase_averaged_nominal_tangent"] is True
    check_sources(row["result"] for row in observed["results"])
    if observed["completed"] != 8:
        raise RuntimeError("H22 observed_v2 runs incomplete")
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


def trial_p3(
    stage, task, profile, scale, policy, actor_set, spec, cache, model, friction,
    authority, backend, baseline, *, folder_root=OUT, retain_forecasts=True,
    completed_count=None, total_count=None, extra_key=None,
):
    folder = folder_root / stage / f"{task.task_id}_{policy}_gain_{scale:.2f}"
    end = folder / "result.json"
    exported = excitation(profile, friction)
    meta = dict(scenario=profile.metadata["scenario"], w3_eval_limit_Nm=BRANCH_PEAK_THRESHOLD_NM)
    key_payload = dict(
        protocol=source(TASKS), phase=stage, policy=policy, scale=scale,
        trial_implementation=source(Path(__file__)),
        controller_source=source(Path(__file__).with_name("h22_S_fast_contact_actor_v1.py")),
        run_source=source(Path(__file__).with_name("h22_S_observed_development_v6d_p2.py")),
        phase_averaged_nominal_tangent=True,
        v6d_p3=True,
    )
    if extra_key is not None:
        key_payload["extra_key"] = extra_key
    key = canonical_hash(key_payload)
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
            wait_slot_p3(baseline, stage)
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
                retain_forecasts=retain_forecasts, signed_torque_trace=False, stage=stage,
            )
    finally:
        actor.close()
    return q, source(end)


def select_rmse_constrained_from_sealed_d(authority):
    """Select policy gains solely from the sealed D384 receipt with <=5% RMSE harm cap vs baseline."""
    d_prior = read(PRIOR_V1_DEVELOPMENT)
    assert d_prior["qualified_model"] == authority.sources
    assert d_prior["trials"] == 384 and d_prior["independent_V_or_S_opened"] is False
    assert d_prior["phase_averaged_nominal_tangent"] is True
    check_sources(row["result"] for row in d_prior["records"])

    ranking = d_prior["ranking"]
    base_policy = "policy0_window"
    cand_policy = "risk_s45_e1000_a10"

    base_usable = [(r, float(s)) for s, r in ranking[base_policy].items() if r["eligible"]]
    assert base_usable
    base_rank, base_scale = min(
        base_usable,
        key=lambda x: (
            x[0]["physics_or_tracking_failures"], x[0]["tracking_failures"],
            x[0]["heavy_mean_peak_Nm"], x[0]["all_mean_RMSE_deg"], x[1],
        ),
    )
    rmse_cap = RMSE_HARM_RATIO_MAX * base_rank["all_mean_RMSE_deg"]

    cand_usable = [
        (r, float(s)) for s, r in ranking[cand_policy].items()
        if r["eligible"] and r["all_mean_RMSE_deg"] <= rmse_cap
    ]
    assert cand_usable, f"No candidate scale meets RMSE cap {rmse_cap:.6f} deg"
    cand_rank, cand_scale = min(
        cand_usable,
        key=lambda x: (
            x[0]["physics_or_tracking_failures"], x[0]["tracking_failures"],
            x[0]["heavy_mean_peak_Nm"], x[0]["all_mean_RMSE_deg"], x[1],
        ),
    )
    selected = {base_policy: base_scale, cand_policy: cand_scale}
    assert selected == {"policy0_window": 1.0, "risk_s45_e1000_a10": 1.0}, selected

    payload = dict(
        utc=utc(),
        schema="H22_V6DP3_RMSE_CONSTRAINED_D_SELECTION_V2",
        qualified_model=authority.sources,
        phase_averaged_nominal_tangent=True,
        observed_v2_phaseavg=source(OBSERVED / "observed_development_results.json"),
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        source_sealed_D384_receipt=source(PRIOR_V1_DEVELOPMENT),
        retained_prior_v1_independent_result=source(PRIOR_V1_INDEPENDENT) if PRIOR_V1_INDEPENDENT.is_file() else None,
        selection_rule=(
            "Zero-leakage D384-only selection: baseline picks minimum-heavy-peak eligible scale; "
            "candidate picks minimum-heavy-peak eligible scale subject to all_mean_RMSE_deg <= 1.05 * baseline_all_mean_RMSE_deg."
        ),
        rmse_harm_ratio_max=RMSE_HARM_RATIO_MAX,
        baseline_all_mean_RMSE_deg=base_rank["all_mean_RMSE_deg"],
        candidate_RMSE_cap_deg=rmse_cap,
        ranking=ranking,
        selected=selected,
        trials=d_prior["trials"],
        independent_V2_or_S2_opened=False,
        G4_pass=False,
    )
    if DEVELOPMENT.exists():
        existing = read(DEVELOPMENT)
        assert existing["selected"] == selected and existing["source_sealed_D384_receipt"] == payload["source_sealed_D384_receipt"]
    else:
        write_new(DEVELOPMENT, payload)
    return read(DEVELOPMENT)


def run():
    guard()
    authority, backend, original, caches = assemble_p3()
    actors = actor_profiles()
    baseline = live_resources()
    d = select_rmse_constrained_from_sealed_d(authority)
    selected = d["selected"]
    print("H22_V6DP3_D_SELECTED", selected, DEVELOPMENT, flush=True)

    if not CALIBRATION.exists():
        rows = profiles(original, "calibration")
        assert len(rows) == 24
        geometry = original["gear_sources"]
        records = []
        envelopes = {p: np.zeros((5, 3)) for p in POLICIES}
        total_expected = 96
        for ref in rows:
            check_sources([ref["metadata"], ref["raw"]])
            prof = load_profile(ref["metadata"]["path"])
            for T, (spec, cache) in sorted(caches.items()):
                task = prof.task_at_temperature(T)
                model, b = realized(spec, cache, prof, geometry)
                for policy in POLICIES:
                    scale = float(selected[policy])
                    result, receipt = trial_p3(
                        "calibration", task, prof, scale, policy, actors, spec, cache,
                        model, b, authority, backend, baseline,
                        retain_forecasts=True, completed_count=len(records), total_count=total_expected,
                    )
                    row = dict(
                        task=task.task_id, source_case=ref["case_id"], T_C=T, policy=policy, gain_scale=scale,
                        heavy=prof.metadata["original_predeclared_heavy"], completed=result["completed"],
                        metrics=result.get("metrics"), result=receipt,
                    )
                    records.append(row)
                    if result["completed"]:
                        e = forecast_error(result, model, spec)
                        envelopes[policy] = np.maximum(envelopes[policy], e)
                    print(
                        "H22_ACTUAL_V6DP3", "calibration", len(records), total_expected,
                        task.task_id, policy, scale, result["completed"], flush=True,
                    )
        assert len(records) == 96
        write_new(CALIBRATION, dict(
            utc=utc(),
            schema="H22_V6DP3_CALIBRATION_ENVELOPE_V2",
            qualified_model=authority.sources,
            phase_averaged_nominal_tangent=True,
            observed_v2_phaseavg=source(OBSERVED / "observed_development_results.json"),
            retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
            development_freeze=source(DEVELOPMENT),
            trials=len(records),
            records=records,
            all_numerically_complete=all(r["completed"] for r in records),
            same_selected_scales=selected,
            error_envelope_Nm={p: e.tolist() for p, e in envelopes.items()},
            formula="Maximum observed absolute forecast error at each registered horizon and branch, "
                    "pooled over the independently generated C cases and both declared temperatures.",
            closed_loop_empirical_envelope_only=True,
            not_fed_to_frozen_actor=True,
            independent_V2_or_S2_opened=False,
            G4_pass=False,
        ))
    c = read(CALIBRATION)
    assert c["development_freeze"] == source(DEVELOPMENT) and c["qualified_model"] == authority.sources
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), status="calibration_complete" if c["all_numerically_complete"] else "calibration_failed",
        stage="calibration_v6d_p3", development=source(DEVELOPMENT), calibration=source(CALIBRATION),
    ))
    guard()
    print("H22_V6DP3_CALIBRATION_DONE", c["all_numerically_complete"], CALIBRATION, flush=True)
    if not c["all_numerically_complete"]:
        raise RuntimeError("v6d_p3 C96 calibration contains a numerical or domain failure")


if __name__ == "__main__":
    run()
