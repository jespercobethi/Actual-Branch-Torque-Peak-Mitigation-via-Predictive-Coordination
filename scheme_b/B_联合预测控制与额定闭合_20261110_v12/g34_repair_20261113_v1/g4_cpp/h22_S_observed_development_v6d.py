"""Run the two predeclared observed S tasks on the qualified V6d-Full-10A H22 contact plant."""
import sys

import numpy as np
from scipy.io import loadmat

from g4_cpp_common import D34, EVIDENCE, guard, read, utc, write_new
from g4_backend import OUTER, TaskABI, TraceABI, array, ct, model_from_dict, ptr, public_frame
from g4_b4_input_v2 import read_b4, task_from_b4
from g4_fourway_driver_v2 import Plant
from g4_native_queue_runner_v3 import available_to_start, check_sources, live_resources, source
from g4_signed_cycle_run_v1 import SignedCycleBackend
from h22_S_closedloop_ports_v6d import QualifiedContactPlantV6d as QualifiedContactPlant, build_contact_cache, canonical_hash, contact_torques, qualify
from h22_S_control_trace_v1 import recover, retain
from h22_S_fast_contact_actor_v1 import FastH22ContactActor
from h22_S_nominal_binding_v1 import ContactNominalSpec, NEW, OUT as NOMINAL_PROOF, TASKS

sys.path.insert(0, str(D34 / "mechanical_gear_v1"))
from gear_closed_loop_campaign_v1 import METRICS


OUT = NEW / "S_release/S004_S011_development_v1"
ACTORS = EVIDENCE / "g4_actor_build_v1_20261113a_actor_compile_receipt.json"
SOURCES = NEW / "S_release/h22_S_input_and_release_preflight.json"
POLICIES = ("policy0_window", "risk_s45_e1000_a10")


def actual_realization(source_data, spec, cache, g):
    from g4_backend import model_dict
    original = read(g["legacy_nominal_reference"]["path"])["nominal_input"]
    v = source_data["true"]
    nominal_r = np.array([x["Rs20_phase_ohm"] for x in original["motors"]])
    scale_R = v[:3] / nominal_r
    models = []
    for m, scale in zip(spec.motors, scale_R, strict=True):
        d = model_dict(m)
        d["Rs20_phase_ohm"] *= float(scale)
        d["metadata"]["actual_R20_ratio"] = float(scale)
        models.append(model_from_dict(d))
    pinion = g["pinion_reflected_at_rotor_kg_m2"]
    ring = g["ring_at_blade_kg_m2"]
    J = tuple((np.asarray(spec.rotor_J) - pinion) * (v[12:15] / original["rotor_J"]) + pinion)
    Jbeta = float((spec.Jbeta - ring) * (v[28] / original["Jbeta"]) + ring)
    assert np.array_equal(v[18:21], spec.N)
    field = canonical_hash([model_dict(m) for m in models])
    contract = canonical_hash(dict(geometry=g, protocol=source(TASKS), actual_exogenous=source_data["source_sha256"]))
    used = dict(
        nominal_model=cache["nominal_model_sha256"], field=field, J=J, Jbeta=Jbeta,
        k=v[21:24].tolist(), c=v[24:27].tolist(), b=v[15:18].tolist(), bbeta=float(v[29]), bus=float(v[30]),
        R20_ratio=scale_R.tolist(), gear_gap_half=spec.contact_half_gap_rad,
        actual_parameter_contract=contract,
    )
    actual = Plant(
        tuple(models), J, tuple(v[15:18]), spec.N, tuple(v[21:24]), tuple(v[24:27]),
        Jbeta, float(v[29]), float(v[30]), "ORIGINAL_SHARED_RESOURCES", field, spec.motor_design_id,
        cache["nominal_model_sha256"], canonical_hash(used), contract,
    )
    return actual, used


def run_one(task, data, actual, actor, authority, spec, config, folder, *,
            retain_forecasts=True, signed_torque_trace=True, stage="observed_development"):
    n = task.validate()
    assert n == 60001
    assert actor.port.nominal_model_sha256 == actual.nominal_model_sha256
    T = array(task.temperatures_C, (n, 3))
    x = np.empty((n, 14))
    diag = np.empty((n - 1, 27))
    U = np.empty((n - 1, 3))
    a = np.empty_like(U)
    voltage = np.empty((n - 1, 3, 2))
    ms = np.full((n - 1) // 10, np.nan)
    diagnostics = np.empty((len(ms), 18))
    trace = TraceABI(ptr(x), ptr(diag), ptr(U), ptr(a), ptr(voltage), 0, 0, -1)
    raw = [array(getattr(task, name)) for name in
           ("reference", "reference_speed", "noise", "load", "true_capacity", "received_capacity")]
    friction = array(data["friction"], (n, 3))
    first = array(task.initial_state, (14,))
    args = TaskABI(n, int(data["substeps"]), float(data["dt"]), *(ptr(v) for v in raw),
                   ptr(T), ptr(T), ptr(friction), ptr(first))
    folder.mkdir(parents=True, exist_ok=False)
    native = QualifiedContactPlant(actor.backend, actual, authority, spec.contact_half_gap_rad)
    state = None
    failure = []
    updates = 0
    actor.reset_native()

    @OUTER
    def outer(y, r, c, out, context):
        nonlocal state, updates
        try:
            values = public_frame(*(np.ctypeslib.as_array(p, (q,)) for p, q in ((y, 14), (r, 2), (c, 3))))
            u, state = actor.outer(values, state)
            d = actor.last_diagnostic
            diagnostics[updates, :15] = d[21:36]
            diagnostics[updates, 15:] = d[[16, 17, 37]]
            updates += 1
            np.ctypeslib.as_array(out, (3,))[:] = u
            return 0
        except Exception as err:
            failure.append(repr(err))
            return 1

    try:
        code = actor.backend.lib.g4_loss_run_timed(
            native.handle, ct.byref(args), outer, actor.native_current_callback,
            actor.native_handle, ct.byref(trace), ptr(ms), len(ms),
        )
        ns, nk = trace.completed_states, trace.completed_steps
        ok = code == 0 and ns == n and nk == n - 1 and updates == len(ms)
        packet, current_trace = retain(folder, U[:nk], a[:nk], task.true_capacity)
        requests, applied = recover(packet, current_trace, task.true_capacity)
        data_arrays = dict(state=x[:ns], voltage=voltage[:nk], full_cycle_ms=ms[:nk // 10])
        if signed_torque_trace:
            data_arrays["raw_branch_torque"] = diag[:nk, :3]
        for name, values in data_arrays.items():
            fpath = folder / (name + ".npy")
            with fpath.open("xb") as stream:
                np.save(stream, np.asarray(values, dtype="<f8"), allow_pickle=False)
            packet[name] = source(fpath)
        if retain_forecasts:
            fpath = folder / "outer_forecast_and_checks.npy"
            with fpath.open("xb") as stream:
                np.save(stream, np.asarray(diagnostics[:updates], dtype="<f8"), allow_pickle=False)
            packet["outer_forecast_and_checks"] = source(fpath)
        report = dict(
            completed=ok, task=task.task_id, task_sha256=task.content_sha256,
            source_exogenous=data["source_sha256"], method=actor.policy, native_code=int(code), completed_steps=int(nk),
            actual_realization=actual.actual_realization_sha256, nominal_model=actual.nominal_model_sha256,
            first_failure=None if ok else dict(
                index=int(trace.failure_index),
                reason=failure[-1] if failure else actor.backend.error(),
            ),
            output=packet, current_trace=current_trace, stage=stage,
            observed_tasks_only=stage == "observed_development", actor=actor.provenance(),
            outer_diagnostic_columns=dict(
                predicted_torque=list(range(15)),
                allocation_sum_residual=15, allocation_bound_violation=16, causal_context=17,
            ),
            prediction_nodes_s=list(spec.nodes_s), outer_updates_completed=updates,
            timing_for_formal_acceptance=False, G4_pass=False,
        )
        if ok:
            tau = contact_torques(x, np.asarray(actual.k), np.asarray(actual.c), np.asarray(actual.N),
                                  np.asarray(spec.contact_half_gap_rad))
            error = float(np.max(np.abs(tau[:-1] - diag[:, :3])))
            assert error < 1e-7
            s = config["scenario"]
            metrics, checks, _ = METRICS(
                physical_tau=tau, time=task.times, state=x, angle_ref=task.reference,
                true_cap=task.true_capacity, received_cap=task.received_capacity, voltage=voltage, iq_applied=applied,
                iq_requested=requests, gear_ratio=actual.N, stiffness=actual.k, diffusion=actual.c, bus_V=actual.bus_V,
                ref_end_s=s["reference_start"] + s["reference_duration"],
                cap_events_s=np.atleast_2d(s["capacity_schedule"])[1:, 0], fallback_steps=0,
                excess_limit_Nm=config["w3_eval_limit_Nm"],
            )
            assert np.isfinite(ms).all() and np.min(ms) >= 0
            assert np.isfinite(diagnostics).all()
            assert np.all(np.isin(diagnostics[:, 17], (1., 2.)))
            report.update(
                metrics=metrics, checks=checks, independent_branch_torque_error_Nm=error,
                online_p99_ms=float(np.quantile(ms, .99)), online_max_ms=float(np.max(ms)),
            )
        write_new(folder / "result.json", report)
        return report
    finally:
        native.close()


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
                        tuning_budget_sha256=canonical_hash(dict(scope="H22_OBSERVED_V1", source=source(SOURCES))),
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
                print("H22_OBSERVED_DEVELOPMENT_TRACE", task.task_id, policy, v["completed"], v["first_failure"], flush=True)
    assert len(results) == 8
    write_new(OUT / "observed_development_results.json", dict(
        utc=utc(), qualified_model=authority.sources,
        total_attempts=len(results), completed=sum(r["completed"] for r in results), results=results,
        formal_new_S_or_V_run=0, G4_pass=False,
    ))
    guard()


if __name__ == "__main__":
    run()
