"""Execute the sealed independent H22 V80 and S16 cohorts under identical resources (V6d-Full-10A + v6d_p2b)."""
from g4_cpp_common import guard, read, utc, write_new
from g4_native_queue_runner_v3 import atomic_snapshot, check_sources, live_resources, source
from h22_S_closedloop_ports_v6d_p2 import V1_OBSERVED_FAILURE
from h22_S_dc_campaign_v6d_p2 import CALIBRATION, DEVELOPMENT, actor_profiles, assemble
from h22_S_export_vs_v6d_p2b import AUTH, PRIOR_V1_RECEIPT, RESULT as INPUTS
from h22_S_nominal_binding_v1 import NEW, TASKS
from h22_S_vs_campaign_v6d_p2 import OUT, PROGRESS, cohort


def run():
    guard()
    verified = read(INPUTS)
    assert verified["verified_independent_inputs"] and verified["release"] == source(AUTH)
    assert verified["actual_exit_code"] == 0 and verified["control_outcomes_generated"] == 0
    release = read(AUTH)["binding"]
    assert release["development"] == source(DEVELOPMENT) and release["calibration"] == source(CALIBRATION)
    d, c = map(read, (DEVELOPMENT, CALIBRATION))
    authority, backend, nominal, caches = assemble()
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
        assert x["schema"] == "B_H22_PRIVATE_EXOGENOUS_VS_AUDITED_V1" and x["protocol"] == source(TASKS)
        groups[stage] = cohort(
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
        utc=utc(), system_conditionally_qualified_for_simulation=True,
        phase_averaged_nominal_tangent=True,
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        retained_prior_v1_matlab_teardown_crash=source(PRIOR_V1_RECEIPT),
        sealed_release=source(AUTH), native_inputs=source(INPUTS), conditional_same_H22_cohorts=groups,
        completed_all_registered_pairs=all_complete, scored_all_registered_attempts=True,
        aggregate_two_cohort_performance_pass=performance_pass, host_cycle_time_numeric_gate_pass=deadline_pass,
        other_motor_factorial_G4_covered=False, hardware_WCET_certified=False, real_thermal_rated=False,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), status="all_attempts_recorded",
        cohorts={
            name: {"registered": result["registered_tasks"], "paired": result["complete_pairs"]}
            for name, result in groups.items()
        },
        result=source(OUT),
    ))
    guard()
    print("H22_V80_S16_NATIVE_CLOSED_LOOP_EXECUTION_SCORING_COMPLETE_V6DP2B", all_complete, performance_pass, OUT, flush=True)


if __name__ == "__main__":
    run()
