"""Run the two predeclared observed S tasks on the qualified V6d-Full-10A H22 contact plant (v6d_p2 phase-averaged tangent).

Strictly additive: writes to S_release/S004_S011_development_v2_phaseavg and preserves
S_release/S004_S011_development_v1 (prior unstable single-angle A20 failure) completely untouched.
"""
import sys

from scipy.io import loadmat

from g4_cpp_common import D34, guard, read, utc, write_new
from g4_backend import model_from_dict
from g4_b4_input_v2 import read_b4, task_from_b4
from g4_native_queue_runner_v3 import available_to_start, check_sources, live_resources, source
from g4_signed_cycle_run_v1 import SignedCycleBackend
from h22_S_closedloop_ports_v6d_p2 import (
    V1_OBSERVED_FAILURE,
    build_contact_cache,
    canonical_hash,
    qualify,
)
from h22_S_fast_contact_actor_v1 import FastH22ContactActor
from h22_S_nominal_binding_v1 import ContactNominalSpec, NEW, OUT as NOMINAL_PROOF
from h22_S_observed_development_v6d import ACTORS, POLICIES, SOURCES, actual_realization, run_one

sys.path.insert(0, str(D34 / "mechanical_gear_v1"))


OUT = NEW / "S_release/S004_S011_development_v2_phaseavg"


def run():
    guard()
    authority = qualify()
    established = read(NOMINAL_PROOF)
    roles = {r["policy"]: r for r in read(ACTORS)["profiles"]}
    for name in POLICIES:
        r = roles[name]
        assert r["actual_exit_code"] == 0 and source(r["dll"])["sha256"] == r["sha256"]
    backend = SignedCycleBackend(authority.sources["backend"]["path"])
    cases = read(SOURCES)["observed_paired_cases_with_actual_raw_readback"]
    samples = [r for r in cases if r["stage"] == "development"]
    assert [x["case_id"] for x in samples] == ["S004", "S011"]
    OUT.mkdir(exist_ok=True)
    baseline = live_resources()
    results = []
    for item in established["operating_sections"]:
        p = dict(item["nominal_spec"])
        p["motors"] = tuple(model_from_dict(x) for x in p["motors"])
        spec = ContactNominalSpec(**p)
        cache = build_contact_cache(spec, authority, backend)
        T = spec.PM_temperature_C
        p_cache = OUT / f"nominal_T{T:g}.json"
        if p_cache.exists():
            assert read(p_cache) == cache
        else:
            write_new(p_cache, cache)
        for case in samples:
            check_sources([case["legacy_source"], case["legacy_meta"]])
            data = read_b4(case["legacy_source"]["path"])
            config = loadmat(case["legacy_meta"]["path"], simplify_cells=True)["cfg"]
            task = task_from_b4(data, case["case_id"] + f"_T{T:g}", T)
            actual, details = actual_realization(data, spec, cache, established["gear_sources"])
            for policy in POLICIES:
                out = OUT / f"{task.task_id}_{policy}"
                old = out / "result.json"
                if old.exists():
                    v = read(old)
                    assert v["task_sha256"] == task.content_sha256 and v["actual_realization"] == actual.actual_realization_sha256
                    check_sources(v["output"].values())
                else:
                    why, _ = available_to_start(live_resources(), baseline, [])
                    if why:
                        raise RuntimeError(why)
                    actor = FastH22ContactActor(
                        spec, cache, backend, roles[policy]["dll"], policy, gain_scale=1.,
                        tuning_budget_sha256=canonical_hash(dict(
                            scope="H22_OBSERVED_V2_PHASEAVG",
                            source=source(SOURCES),
                            phase_averaged_nominal_tangent=True,
                        )),
                        retain_history=False, nominal_losses=(authority.loss_spec,) * 3,
                    )
                    try:
                        v = run_one(task, data, actual, actor, authority, spec, config, out)
                    finally:
                        actor.close()
                results.append(dict(
                    task=task.task_id, policy=policy, completed=v["completed"], result=source(old),
                    realization=details, first_failure=v["first_failure"],
                ))
                print("H22_OBSERVED_DEVELOPMENT_V2_PHASEAVG_TRACE", task.task_id, policy, v["completed"], v["first_failure"], flush=True)
    assert len(results) == 8
    write_new(OUT / "observed_development_results.json", dict(
        utc=utc(), qualified_model=authority.sources,
        phase_averaged_nominal_tangent=True,
        full_harmonic_actual_plant_and_inner_PI_preserved=True,
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        total_attempts=len(results), completed=sum(r["completed"] for r in results), results=results,
        formal_new_S_or_V_run=0, G4_pass=False,
    ))
    guard()


if __name__ == "__main__":
    run()
