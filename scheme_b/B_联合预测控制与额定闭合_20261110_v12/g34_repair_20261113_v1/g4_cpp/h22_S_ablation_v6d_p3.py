"""Paper-grade ablation & robustness matrix for H22 v6d_p3 (Blocks A-E, 576 resumable C++ closed-loop trials).

Strictly additive: writes ONLY under S_release/H22_D_C_campaign_v2_p3/ablation/ and
S_release/h22_S_ablation_robustness_result_v1_p3.json. Never touches any v1..v6d_p2b files.

Blocks:
- Block A (gain_ablation_S16_v2): S16_v2 at 100 C, matched gains 0.8 & 1.2 (64 trials; pairs with 1.0 from P3-3).
- Block B (temp_sweep_S16_v2): S16_v2 at gain 1.0, temperatures 20/40/60/80/120 C (160 trials; pairs with 100 C).
- Block C (physics_ablation_S16_v2): S16_v2 at 100 C, gain 1.0, 3 physics ablations:
    1) no_backlash_ideal_contact (contact_half_gap_rad = 0)
    2) zero_dynamic_loss (PM_eddy = stator_core = rotor_core = 0, full static + copper + backlash)
    3) harmonic0_ideal_motor (exact harmonic==0 phase-averaged motor plant + controller)
  (96 trials total; pairs with full-physics S16_v2 from P3-3).
- Block D (posthoc_v1_matched_gain_diag): Post-hoc diagnostic ONLY (clearly labeled) running risk @ 1.0 on
  V80_v1 (40 C) + S16_v1 (100 C) (96 trials) to pair read-only against sealed v1 policy0 @ 1.0 (incl. V003!).
- Block E (hot_stress_large_V80_v2_T100): Large-sample 80-pair hot-stress evaluation of V80_v2 at 100 C, gain 1.0 (160 trials).
"""
from dataclasses import replace
import hashlib
from pathlib import Path

import numpy as np

from g4_backend import model_from_dict
from g4_cpp_common import guard, read, utc, write_new
from g4_dc_exogenous import load_profile
from g4_fourway_driver_v2 import Task
from g4_joint_metrics_v1 import compare_paired
from g4_native_queue_runner_v3 import atomic_snapshot, check_sources, live_resources, source
from g4_signed_loss_backend_v1 import SignedLossSpec
from h22_contact_loss_port_v3 import LAW_V3
from h22_S_closedloop_ports_v6d import QualifiedH22V6d
from h22_S_closedloop_ports_v6d_p2 import build_contact_cache, phase_average_model
from h22_S_dc_campaign_v6d_p2 import actor_profiles, realized
from h22_S_dc_v6d_p3 import (
    OUT as ROOT_P3,
    PRIOR_V1_INDEPENDENT,
    PROGRESS,
    assemble_p3,
    trial_p3,
)
from h22_S_export_vs_v6d_p2b import RESULT as V1_INPUTS
from h22_S_export_vs_v6d_p3 import RESULT as V2_INPUTS
from h22_S_nominal_binding_v1 import NEW, TASKS, equilibrium
import h22_S_observed_development_v6d as obs_v6d_mod
from h22_S_observed_development_v6d_p2 import POLICIES
from h22_S_static_model_recover_v2 import sealed_authority
from h22_S_vs_campaign_v6d_p3 import OUT as V2_CAMPAIGN_RESULT


OUT = NEW / "S_release/h22_S_ablation_robustness_result_v1_p3.json"
ABL_ROOT = ROOT_P3 / "ablation"


def exact_cpp_branch_torques(x, k, c, N, half_gap):
    """Exact match to C++ g4_backend_fast_v1.cpp: unilateral when half_gap > 0, bilateral when half_gap == 0."""
    x = np.asarray(x)
    angle = x[..., [0, 4, 8]] / N - x[..., 12, None]
    rate = x[..., [1, 5, 9]] / N - x[..., 13, None]
    half = np.asarray(half_gap, dtype=float)
    bilateral = k * angle + c * rate
    side = np.sign(angle)
    contact = np.maximum(np.abs(angle) - half, 0.0)
    unilateral = np.where(contact > 0.0, side * np.maximum(k * contact + c * side * rate, 0.0), 0.0)
    return np.where(half > 0.0, unilateral, bilateral)


def task_at_ablation_temperature(profile, temperature_C):
    """Build a Task at any temperature inside the qualified [20, 120] C field-map domain for ablation sweeps."""
    T = float(temperature_C)
    assert 20.0 <= T <= 120.0
    n = len(profile.times)
    fields = dict(
        times=profile.times,
        reference=profile.reference,
        reference_speed=profile.reference_speed,
        noise=profile.noise,
        load=profile.load,
        true_capacity=profile.true_capacity,
        received_capacity=profile.received_capacity,
        temperatures_C=np.full((n, 3), T),
        initial_state=profile.initial_state,
    )
    digest = hashlib.sha256(
        b"".join(np.asarray(v, dtype="<f8").tobytes(order="C") for v in fields.values())
    ).hexdigest()
    task = Task(f"{profile.metadata['case_id']}_T{T:g}", **fields, content_sha256=digest)
    task.validate()
    return task


def build_variant_spec_cache(
    T, authority, backend, nominal, *, half_gap_zero=False, zero_loss=False, harmonic0=False,
):
    """Build deterministic ContactNominalSpec + phase-averaged A20 cache + authority for an ablation variant."""
    _, lock = sealed_authority()
    gear = dict(nominal["gear_sources"])
    mechanical = read(gear["legacy_nominal_reference"]["path"])["nominal_input"]
    if half_gap_zero:
        gear["gap_half_rad"] = 0.0
    if harmonic0:
        m_full = model_from_dict(lock["numerical_model"])
        m_h0 = phase_average_model(m_full)
        from g4_backend import model_dict
        lock_use = dict(lock, numerical_model=model_dict(m_h0))
    else:
        lock_use = lock

    spec, _ = equilibrium(float(T), lock_use, mechanical, gear, backend)

    if zero_loss:
        ls = authority.loss_spec
        z_vals = np.zeros_like(ls.values_W)
        z_vals.setflags(write=False)
        zero_spec = replace(ls, values_W=z_vals)
        auth_use = QualifiedH22V6d(authority.field, zero_spec, authority.sources)
    else:
        auth_use = authority

    cache = build_contact_cache(spec, auth_use, backend)
    return spec, cache, auth_use


def summarize_paired_records(manifest_cases, results_by_case):
    paired = []
    per_policy = {p: {"attempted": 0, "completed": 0, "failed": 0, "max_rpm": []} for p in POLICIES}
    failures = []
    for row in manifest_cases:
        cid = row["case"]
        rec = results_by_case.get(cid, {})
        pair_item = []
        for p in POLICIES:
            if p not in rec:
                continue
            r = rec[p]
            per_policy[p]["attempted"] += 1
            if r["completed"]:
                per_policy[p]["completed"] += 1
                per_policy[p]["max_rpm"].append(float(r["checks"]["maximum_motor_rpm"]))
                pair_item.append(dict(r["metrics"], case_id=cid, scenario_class=r["_source_class"]))
            else:
                per_policy[p]["failed"] += 1
                failures.append(dict(case=cid, policy=p, first_failure=r.get("first_failure")))
        if len(pair_item) == 2:
            paired.append(tuple(pair_item))
    for p in POLICIES:
        rpms = per_policy[p].pop("max_rpm")
        per_policy[p]["max_motor_rpm_max"] = round(float(max(rpms)), 3) if rpms else None
    perf = compare_paired(paired) if paired else None
    return dict(
        registered_tasks=len(manifest_cases),
        complete_pairs=len(paired),
        full_complete=(len(paired) == len(manifest_cases)),
        per_policy=per_policy,
        paired_performance=perf,
        failures=failures,
    )


def run_paired_block(
    block_name, manifest, T, scale, spec, cache, auth_use, backend, nominal, actors, baseline,
    *, extra_key,
):
    results_by_case = {}
    records = []
    total = 2 * len(manifest["cases"])
    for row in manifest["cases"]:
        check_sources([row["source"], row["metadata"]])
        profile = load_profile(row["metadata"]["path"])
        task = task_at_ablation_temperature(profile, float(T))
        model, b = realized(spec, cache, profile, nominal["gear_sources"])
        results_by_case[row["case"]] = {}
        for p in POLICIES:
            q, receipt = trial_p3(
                block_name, task, profile, float(scale), p, actors, spec, cache,
                model, b, auth_use, backend, baseline,
                folder_root=ABL_ROOT, retain_forecasts=False,
                completed_count=len(records), total_count=total,
                extra_key=extra_key,
            )
            q_copy = dict(q, _source_class=profile.metadata["source_class"])
            results_by_case[row["case"]][p] = q_copy
            records.append(dict(
                case=row["case"], policy=p, T_C=float(T), gain_scale=float(scale),
                completed=q["completed"], first_failure=q["first_failure"], result=receipt,
            ))
            print("H22_ABLATION_V6DP3", block_name, len(records), total, row["case"], p, q["completed"], flush=True)
    summary = summarize_paired_records(manifest["cases"], results_by_case)
    summary.update(block=block_name, T_C=float(T), gain_scale=float(scale), records=records)
    return summary


def run_posthoc_v1_diag(authority, backend, nominal, caches, actors, baseline):
    """Post-hoc diagnostic ONLY: run risk @ 1.0 on V80_v1 & S16_v1 and pair read-only with v1 policy0 @ 1.0."""
    v1_inputs = read(V1_INPUTS)
    v1_res = read(PRIOR_V1_INDEPENDENT)
    stages_map = {s["stage"]: read(s["manifest"]["path"]) for s in v1_inputs["stages"]}
    temps = {"validation": 40.0, "stress": 100.0}
    out_groups = {}
    for stage in ("validation", "stress"):
        T = temps[stage]
        spec, cache = caches[T]
        manifest = stages_map[stage]
        v1_trajs = {
            (t["case"], t["policy"]): read(t["result"]["path"])
            for t in v1_res["conditional_same_H22_cohorts"][stage]["trajectories"]
        }
        results_by_case = {}
        records = []
        block_name = f"posthoc_v1_risk_g1p0_{stage}"
        total = len(manifest["cases"])
        for row in manifest["cases"]:
            check_sources([row["source"], row["metadata"]])
            profile = load_profile(row["metadata"]["path"])
            task = profile.task_at_temperature(T)
            model, b = realized(spec, cache, profile, nominal["gear_sources"])
            q_risk, receipt = trial_p3(
                block_name, task, profile, 1.0, "risk_s45_e1000_a10", actors, spec, cache,
                model, b, authority, backend, baseline,
                folder_root=ABL_ROOT, retain_forecasts=False,
                completed_count=len(records), total_count=total,
                extra_key=dict(posthoc_v1_diag=True, stage=stage),
            )
            q_base = v1_trajs[(row["case"], "policy0_window")]
            results_by_case[row["case"]] = {
                "policy0_window": dict(q_base, _source_class=profile.metadata["source_class"]),
                "risk_s45_e1000_a10": dict(q_risk, _source_class=profile.metadata["source_class"]),
            }
            records.append(dict(
                case=row["case"], policy="risk_s45_e1000_a10", T_C=T, gain_scale=1.0,
                completed=q_risk["completed"], first_failure=q_risk["first_failure"], result=receipt,
            ))
            print("H22_ABLATION_V6DP3", block_name, len(records), total, row["case"], "risk_s45_e1000_a10", q_risk["completed"], flush=True)
        summary = summarize_paired_records(manifest["cases"], results_by_case)
        summary.update(
            block=block_name, stage=stage, T_C=T, gain_scale=1.0,
            posthoc_diagnostic_only=True, baseline_reused_readonly_from_v1=True,
            records=records,
        )
        out_groups[stage] = summary
    return out_groups


def run():
    guard()
    obs_v6d_mod.contact_torques = exact_cpp_branch_torques
    ABL_ROOT.mkdir(parents=True, exist_ok=True)
    assert V2_CAMPAIGN_RESULT.is_file(), "Must finish V80_v2+S16_v2 independent campaign before ablation"
    v2_inputs = read(V2_INPUTS)
    assert v2_inputs["verified_independent_inputs"] and v2_inputs["actual_exit_code"] == 0
    v2_manifests = {s["stage"]: read(s["manifest"]["path"]) for s in v2_inputs["stages"]}
    s16_v2 = v2_manifests["stress"]
    v80_v2 = v2_manifests["validation"]

    authority, backend, nominal, caches = assemble_p3()
    actors = actor_profiles()
    baseline = live_resources()

    # Block A: Gain-scale ablation on S16_v2 at 100 C (0.8 & 1.2; 1.0 already in P3-3)
    spec_100, cache_100 = caches[100.0]
    block_a = {}
    for g in (0.8, 1.2):
        name = f"blockA_gain_{str(g).replace('.', 'p')}_S16_v2"
        block_a[str(g)] = run_paired_block(
            name, s16_v2, 100.0, g, spec_100, cache_100, authority, backend, nominal, actors, baseline,
            extra_key=dict(block="A", gain=g),
        )

    # Block B: Full-temperature sweep on S16_v2 at gain 1.0 (20, 40, 60, 80, 120 C; 100 C already in P3-3)
    block_b = {}
    for T in (20.0, 40.0, 60.0, 80.0, 120.0):
        name = f"blockB_temp_T{int(T)}_S16_v2"
        if T in caches:
            sp, ca = caches[T]
            au = authority
        else:
            sp, ca, au = build_variant_spec_cache(T, authority, backend, nominal)
        block_b[f"T{int(T)}"] = run_paired_block(
            name, s16_v2, T, 1.0, sp, ca, au, backend, nominal, actors, baseline,
            extra_key=dict(block="B", T_C=T),
        )

    # Block C: Physics-fidelity ablation on S16_v2 at 100 C, gain 1.0
    block_c = {}
    variants = (
        ("no_backlash_ideal_contact", dict(half_gap_zero=True, zero_loss=False, harmonic0=False)),
        ("zero_dynamic_loss", dict(half_gap_zero=False, zero_loss=True, harmonic0=False)),
        ("harmonic0_ideal_motor", dict(half_gap_zero=False, zero_loss=False, harmonic0=True)),
    )
    for vname, kwargs in variants:
        sp, ca, au = build_variant_spec_cache(100.0, authority, backend, nominal, **kwargs)
        block_c[vname] = run_paired_block(
            f"blockC_{vname}_S16_v2", s16_v2, 100.0, 1.0, sp, ca, au, backend, nominal, actors, baseline,
            extra_key=dict(block="C", variant=vname),
        )

    # Block D: Post-hoc diagnostic ONLY on V80_v1 + S16_v1 (risk @ 1.0 paired read-only with v1 policy0 @ 1.0)
    block_d = run_posthoc_v1_diag(authority, backend, nominal, caches, actors, baseline)

    # Block E: Large-sample 80-pair hot-stress evaluation (V80_v2 at 100 C, gain 1.0)
    block_e = run_paired_block(
        "blockE_hot_stress_V80_v2_T100", v80_v2, 100.0, 1.0, spec_100, cache_100,
        authority, backend, nominal, actors, baseline,
        extra_key=dict(block="E", T_C=100.0),
    )

    write_new(OUT, dict(
        utc=utc(),
        schema="H22_V6DP3_ABLATION_AND_ROBUSTNESS_MATRIX_V1",
        qualified_model=authority.sources,
        reference_v2_independent_campaign=source(V2_CAMPAIGN_RESULT),
        retained_prior_v1_independent_result=source(PRIOR_V1_INDEPENDENT),
        blockA_gain_ablation_S16_v2=block_a,
        blockB_temp_sweep_S16_v2=block_b,
        blockC_physics_ablation_S16_v2=block_c,
        blockD_posthoc_v1_matched_gain_diag=block_d,
        blockE_hot_stress_large_V80_v2_T100=block_e,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), status="ablation_matrix_complete", stage="ablation_robustness_v6d_p3",
        result=source(OUT),
    ))
    guard()
    print("H22_ABLATION_ROBUSTNESS_COMPLETE_V6DP3", OUT, flush=True)


if __name__ == "__main__":
    run()
