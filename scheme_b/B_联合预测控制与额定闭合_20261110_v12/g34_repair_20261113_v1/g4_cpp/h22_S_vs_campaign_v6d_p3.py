"""Execute sealed fresh-seed H22 V80_v2 and S16_v2 cohorts under identical resources (V6d-Full-10A + v6d_p3).

Strictly additive: writes to S_release/h22_S_independent_campaign_result_v2_p3.json and
S_release/H22_D_C_campaign_v2_p3/, preserving v1 results completely untouched.
"""
import numpy as np

from g4_cpp_common import guard, read, utc, write_new
from g4_dc_exogenous import load_profile
from g4_joint_metrics_v1 import compare_paired
from g4_native_queue_runner_v3 import atomic_snapshot, check_sources, live_resources, source
from h22_S_closedloop_ports_v6d_p2 import V1_OBSERVED_FAILURE
from h22_S_dc_campaign_v6d_p2 import actor_profiles, realized
from h22_S_dc_v6d_p3 import (
    CALIBRATION,
    DEVELOPMENT,
    OUT as ROOT_P3,
    PRIOR_V1_INDEPENDENT,
    PROGRESS,
    assemble_p3,
    trial_p3,
)
from h22_S_export_vs_v6d_p2 import TEMPS
from h22_S_export_vs_v6d_p3 import AUTH_V2, RESULT as INPUTS, SEED_REG_V2
from h22_S_nominal_binding_v1 import NEW, TASKS
from h22_S_observed_development_v6d_p2 import POLICIES
from h22_S_vs_campaign_v6d_p2 import observed_envelope


OUT = NEW / "S_release/h22_S_independent_campaign_result_v2_p3.json"


def cohort_p3(stage, manifest, selection, envelope, authority, backend, nominal, caches, actors, baseline):
    expected = {"validation": 80, "stress": 16}[stage]
    assert len(manifest["cases"]) == expected
    T = TEMPS[stage]
    spec, cache = caches[T]
    stage_dir = f"{stage}_v2"
    available = []
    actual_receipts = []
    durations = {p: [] for p in POLICIES}
    for row in manifest["cases"]:
        check_sources([row["source"], row["metadata"]])
        profile = load_profile(row["metadata"]["path"])
        assert profile.metadata["case_id"] == row["case"] and profile.metadata["stage"] == stage
        assert profile.metadata["sha256"] == row["source"]["sha256"]
        task = profile.task_at_temperature(T)
        model, b = realized(spec, cache, profile, nominal["gear_sources"])
        paired = []
        for p in POLICIES:
            result, receipt = trial_p3(
                stage_dir, task, profile, float(selection[p]), p, actors, spec, cache,
                model, b, authority, backend, baseline,
                folder_root=ROOT_P3, retain_forecasts=True,
                completed_count=len(actual_receipts), total_count=2 * expected,
            )
            diagnostic = None
            if result["completed"]:
                assert result["actual_realization"] == model.actual_realization_sha256
                diagnostic = observed_envelope(result, np.asarray(envelope[p]), model, spec)
                samples = np.load(result["output"]["full_cycle_ms"]["path"], allow_pickle=False)
                assert samples.shape == (6000,) and np.isfinite(samples).all() and (samples >= 0).all()
                durations[p].append(samples)
                observed = dict(result["metrics"], case_id=row["case"], scenario_class=profile.metadata["source_class"])
                paired.append(observed)
            actual_receipts.append(dict(
                case=row["case"], policy=p, T_C=T, completed=result["completed"],
                condition_realization=model.actual_realization_sha256, task=task.content_sha256,
                result=receipt, checked_envelope=diagnostic, first_failure=result["first_failure"],
            ))
            print("H22_VS_INDEPENDENT_V6DP3", stage, row["case"], p, result["completed"], flush=True)
        if len(paired) == 2:
            available.append(tuple(paired))
        atomic_snapshot(PROGRESS, dict(
            utc=utc(), stage=stage_dir, status="running", paired_cases=len(available),
            completed_attempt_records=len(actual_receipts), planned_attempts=2 * expected,
        ))
    full = len(available) == expected
    performance = compare_paired(available) if full else None
    diag_performance = compare_paired(available) if (not full and available) else None
    timing = {}
    original = read(TASKS)["performance_gates"]["additional"]
    for p, groups in durations.items():
        if groups:
            v = np.concatenate(groups)
            p99, maximum = float(np.quantile(v, .99)), float(np.max(v))
            timing[p] = dict(
                samples=len(v), p99_ms=p99, max_ms=maximum, all_first_cycles_included=True,
                passes_numeric_limits_on_this_host=bool(
                    full and len(v) >= original["latency_sample_updates"]
                    and p99 <= original["online_latency_p99_ms_max"]
                    and maximum <= original["online_latency_max_ms"]
                ),
            )
    return dict(
        stage=stage, registered_tasks=expected, attempted=len(actual_receipts), complete_pairs=len(available),
        full_cohort_complete=full, performance=performance,
        diagnostic_subset_performance=diag_performance,
        host_cycle_timings=timing, trajectories=actual_receipts,
    )


def run():
    guard()
    verified = read(INPUTS)
    assert verified["verified_independent_inputs"] and verified["release"] == source(AUTH_V2)
    assert verified["actual_exit_code"] == 0 and verified["control_outcomes_generated"] == 0
    release = read(AUTH_V2)["binding"]
    assert release["development_v2_p3"] == source(DEVELOPMENT) and release["calibration_v2_p3"] == source(CALIBRATION)
    d, c = map(read, (DEVELOPMENT, CALIBRATION))
    authority, backend, nominal, caches = assemble_p3()
    assert authority.sources == release["qualified_model"]
    assert d["selected"] == release["preselected_gains"] and c["all_numerically_complete"]
    actors = actor_profiles()
    baseline = live_resources()
    s = {r["stage"]: r for r in verified["stages"]}
    assert set(s) == {"validation", "stress"}
    groups = {}
    for stage in ("validation", "stress"):
        p = s[stage]["manifest"]
        check_sources([p])
        x = read(p["path"])
        assert x["schema"] == "B_H22_PRIVATE_EXOGENOUS_VS_AUDITED_V2_P3" and x["protocol"] == source(TASKS)
        groups[stage] = cohort_p3(
            stage, x, d["selected"], c["error_envelope_Nm"], authority, backend,
            nominal, caches, actors, baseline,
        )
    all_complete = all(row["full_cohort_complete"] for row in groups.values())
    performance_pass = all_complete and all(row["performance"]["trajectory_performance_pass"] for row in groups.values())
    deadline_pass = all_complete and all(
        len(row["host_cycle_timings"]) == 2
        and all(t["passes_numeric_limits_on_this_host"] for t in row["host_cycle_timings"].values())
        for row in groups.values()
    )
    write_new(OUT, dict(
        utc=utc(),
        schema="H22_V6DP3_INDEPENDENT_FRESH_SEED_CAMPAIGN_V2",
        system_conditionally_qualified_for_simulation=True,
        phase_averaged_nominal_tangent=True,
        rmse_constrained_d_selection=True,
        selected_gains=d["selected"],
        seed_registration_v2=source(SEED_REG_V2),
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        retained_prior_v1_independent_result=source(PRIOR_V1_INDEPENDENT) if PRIOR_V1_INDEPENDENT.is_file() else None,
        sealed_release_v2=source(AUTH_V2),
        native_inputs_v2=source(INPUTS),
        conditional_same_H22_cohorts=groups,
        completed_all_registered_pairs=all_complete,
        scored_all_registered_attempts=True,
        aggregate_two_cohort_performance_pass=performance_pass,
        host_cycle_time_numeric_gate_pass=deadline_pass,
        other_motor_factorial_G4_covered=False,
        hardware_WCET_certified=False,
        real_thermal_rated=False,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), status="independent_v2_p3_scored",
        cohorts={
            name: {"registered": result["registered_tasks"], "paired": result["complete_pairs"]}
            for name, result in groups.items()
        },
        result=source(OUT),
    ))
    guard()
    print("H22_V80_S16_V2_NATIVE_CLOSED_LOOP_COMPLETE_V6DP3", all_complete, performance_pass, OUT, flush=True)


if __name__ == "__main__":
    run()
