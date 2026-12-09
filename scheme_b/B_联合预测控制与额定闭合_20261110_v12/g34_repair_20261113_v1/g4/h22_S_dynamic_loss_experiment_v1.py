"""Measure and independently check the signed V20 loss grid for the original S task."""
import argparse
import itertools
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import W34, guard, read, utc
from g4_collect_native_queue_v3 import COMPONENTS, difference
from g4_fit_native_coenergy_v3 import canonical_hash
from g4_native_queue_runner_two_speed_v1 import (
    GIB, atomic_snapshot, available_to_start, check_sources, live_resources,
    previous_attempt, source, write_new,
)
from g4_native_storage_plan_v3 import footprint
from h22_initial_protocol_v1 import edit
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_second_speed_v1 import PLAN as ANCHORS, OUT as ANCHOR_RESULT
from h22_S_rotating_loss_sign_probes_v1 import RESULT as ORIGINAL_NEGATIVE
from h22_S_static_model_recover_v2 import SEALED
from h22_fullsuite_new_location_v1 import NEW, TASKS


PLAN = NEW / "S_release/h22_S_loss_grid_manifest_v1.json"
LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v1.json"
RESULT = NEW / "S_release/h22_S_loss_grid_validation_v1.json"
PROGRESS = NEW / "logs/S_loss_grid_live_v1.json"
AUDITS = NEW / "S_release/loss_grid_readback_v1"
GRID = ((20, 120), (-2, 2), (-82, 0, 82), (-500, -200, 200, 500))
HOLDOUT = tuple((80, 0, 41*sign_current, speed*direction)
                for speed, direction, sign_current in itertools.product((100, 350), (-1, 1), (-1, 1)))
REFINE = ((20, -2, -82, -500), (120, 2, 82, 500))
REGULARIZATION_RAD_S = 2.5
EXT_RUNNER = HERE / "h22_S_loss_grid_runner_v1.py"
CPP_PROOF = NEW / "S_release/contact_port_v1/contact_software_only_proof.json"


def slot_key(row):
    return tuple(row[k] for k in ("temperature_C", "id_A", "iq_A", "rpm"))


def prepare():
    guard()
    anchors = read(ANCHORS)
    negative = read(ORIGINAL_NEGATIVE)
    p = read(TASKS)
    assert p["model_coverage"]["rpm"] == [-500,500] and p["model_coverage"]["temperature_C"] == [20,120]
    assert p["model_coverage"]["proposed_Id_A"] == [-2,2] and p["model_coverage"]["proposed_Iq_A"] == [-82,82]
    assert read(SEALED)["ready_for_blind_native_solve"] and negative["count_new"] == 2
    check_sources(anchors["source_manifest"])
    r = read(CPP_PROOF)
    dll = r["compiled"]
    check_sources([dll])
    w = HERE / "h22_S_rotating_loss_worker_v1.py"
    v = HERE / "h22_S_rotating_loss_watchdog_v1.py"
    worker = HERE / "h22_S_loss_grid_worker_v1.py"
    watcher = HERE / "h22_S_loss_grid_watchdog_v1.py"
    evidence = HERE / "h22_S_loss_grid_evidence_v1.py"
    base_evidence = HERE / "g4_native_evidence_two_speed_v1.py"
    base_runner = HERE / "g4_native_queue_runner_two_speed_v1.py"
    parameter_line = """point=job['points'][0];T=job['temperature_C'];rpm=point['rpm'];Iq=point['iq_A'];assert abs(rpm) in (200,500) and abs(Iq)<=82 and point["id_A"]==0"""
    worker_ref = edit(w, worker, [
        ("def postprocess(app,setup,folder,axis,rpm,Iq,T,dt,stop):",
         "def postprocess(app,setup,folder,axis,rpm,Id,Iq,T,dt,stop):"),
        ("assert np.max(abs(idiq[0]))<1e-3", "assert np.max(abs(idiq[0]-Id))<1e-3"),
        ("rpm=rpm,id_A=0,iq_A=Iq,phase_current_peak_A=abs(Iq)",
         "rpm=rpm,id_A=Id,iq_A=Iq,phase_current_peak_A=math.hypot(Id,Iq)"),
        ("geometric_copper_total_W=1.5*R*Iq**2", "geometric_copper_total_W=1.5*R*(Id**2+Iq**2)"),
        (parameter_line, """point=job['points'][0];T=job['temperature_C'];rpm=point['rpm'];Id=point['id_A'];Iq=point['iq_A'];assert abs(rpm) in (100,200,350,500) and abs(Id)<=2 and abs(Iq)<=82"""),
        ("APP['G4_Id']='0A'", "APP['G4_Id']=f'{Id}A'"),
        ("postprocess(APP,'G4Signed500',folder,axis,rpm,Iq,T,dt,stop)", "postprocess(APP,'G4Signed500',folder,axis,rpm,Id,Iq,T,dt,stop)"),
    ])
    watchdog_ref = edit(v, watcher, [(w.name, worker.name)])
    evidence_ref = edit(base_evidence, evidence, [('abs(row["rpm"]) in (200, 500)', 'abs(row["rpm"]) in (100, 200, 350, 500)')])
    runner_ref = edit(base_runner, EXT_RUNNER, [(base_evidence.stem, evidence.stem)])
    jobs = []
    # Interleave temperatures/directions early so truncation cannot create a sign-only packet.
    T_axis, Id_axis, Iq_axis, Rpm_axis = GRID
    for role, states, levels in (
            ("grid", [(T,d,q,rpm) for rpm,q,d,T in itertools.product((200,-200,500,-500), (82,-82,0), Id_axis, T_axis)], ((1,800),)),
            ("refine", REFINE, ((1,1600),(2,1600))),
            ("blind", HOLDOUT, ((1,800),))):
        for (T,d,q,rpm), (level, steps) in itertools.product(states, levels):
            axis = lambda x: ("n" if x<0 else "p")+str(abs(x))
            label = f"h22a_full_loss_{role}_T{T}_D{axis(d)}_Q{axis(q)}_R{axis(rpm)}_M{level}_A{steps}"
            f = NEW / "model_jobs" / f"{label}.json"
            mesh = {1:(5,.5),2:(3,.33)}[level]
            dt = (.08*500/abs(rpm))/steps
            assert abs(abs(rpm)*dt*6 - 240/steps) < 1e-12
            write_new(f, dict(label=label, tilt_deg=20, temperature_C=T, steel_mm=mesh[0], gap_mm=mesh[1],
                points=[dict(id_A=d,iq_A=q,rpm=rpm)], dt_s=dt, native_cores=1,
                purpose=f"H22_signed_loss_{role}"))
            jobs.append(dict(label=label, group=label, phase=role, tilt_deg=20, temperature_C=T, kind="loss", points=1,
                mesh_level=level, params=source(f), watchdog=watchdog_ref,
                native_result=str(NEW/"models"/label/"worker_result.json"),
                watchdog_result=str(NEW/"control"/label/"watchdog_result.json")))
    assert len(jobs) == 60 and {slot_key(dict(p["points"][0], temperature_C=p["temperature_C"]))
               for j in jobs if j["phase"]=="grid" for p in (read(j["params"]["path"]),)} == set(itertools.product(*GRID))
    old = [r["signed_finite_case"] for r in anchors["original_completed_h22_witnesses"]]
    projected_case = max(footprint(Path(r["native_project"]["path"]).parent)["rounded_4KiB_bytes"] *
                         (1.85 if r["time_step_s"] >= .0001 else 1.05) for r in old)
    forecast = math.ceil(1.35*(projected_case/1.8*56 + projected_case*4))
    current = footprint(W34)["rounded_4KiB_bytes"]
    assert current + forecast + 4.0*GIB <= 30*GIB
    write_new(PLAN, dict(schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), jobs=jobs,
        groups={j["group"]:1 for j in jobs}, source_manifest=anchors["source_manifest"] + [
            source(x) for x in (Path(__file__), ANCHORS, SEALED, TASKS, CPP_PROOF, w, v, base_evidence, base_runner,
                 HERE/"h22_rated_acceptance_v2.py", HERE/"g4_signed_second_speed_stage_v1.py")] +
            [worker_ref, watchdog_ref, evidence_ref, runner_ref, dll],
        independently_reused_sources=[], compiled_signed_loss_evaluator=dll, grid_axes=GRID, blind_coordinates=HOLDOUT,
        matched_mesh_time_coordinates=REFINE, predicted_added_rounded_bytes=forecast,
        same_task_temperature_current_speed_coverage=True, dynamic_loss_model_fitted_here=False, G4_pass=False))
    print("H22_SIGNED_LOSS_GRID_48_TRAIN_4_REFINEMENT_8_BLIND_PREPARED", PLAN, forecast, flush=True)
    guard()


def run_native(plan, tag, phase):
    from h22_S_loss_grid_runner_v1 import audit_completed_job, run as native_run
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    baseline = live_resources()
    for job in plan["jobs"]:
        if job["phase"] != phase:
            continue
        label = job["label"]
        packet = AUDITS / f"{label}.json"
        if packet.is_file():
            assert read(packet)["job"] == job["params"] and previous_attempt(job)[0] == "COMPLETED"
            continue
        progress = dict(utc=utc(), phase=phase, completed_native_cases=len(list(AUDITS.glob("*.json"))),
                        total_native_cases=60, active_label=label)
        atomic_snapshot(PROGRESS, dict(progress, status="running"))
        try:
            state = previous_attempt(job)[0]
            if state == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                native_run(PLAN, tag+"_"+label, [job["group"]], workers=1, max_new=1)
            assert previous_attempt(job)[0] == "COMPLETED"
            case = audit_completed_job(job)
            saved = check_saved_decimal(job)
            assert case["passed"] and case["loss"]["native_axis_value_hashes_exact"]
            write_new(packet, dict(job=job["params"], case=case["loss"], mesh=job["mesh_level"],
                                   configuration=saved, phase=phase))
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(progress, status="stopped_with_evidence_preserved",
                                           blocked_at=label, error=repr(err)))
            raise


def collected(plan, phase):
    result = []
    for job in (j for j in plan["jobs"] if j["phase"] == phase):
        file = AUDITS / f"{job['label']}.json"
        receipt = read(file)
        assert receipt["job"] == job["params"] and receipt["phase"] == phase and receipt["mesh"] == job["mesh_level"]
        c, native = receipt["case"], receipt["configuration"]
        check_sources([c[k] for k in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        check_sources([native["project"]] + [r["source"] for r in native["profiles"]])
        result.append(dict(receipt=source(file), **receipt))
    return result


def native_map(data, dll):
    sys.path.insert(0,str(HERE.parent/"g4_cpp"))
    from g4_signed_loss_backend_v1 import SignedLossSpec, SignedLossBackend, NativeSignedLoss
    omega = tuple(rpm*math.pi/30 for rpm in GRID[-1])
    values = np.asarray(data["loss_W"])
    spec = SignedLossSpec(*GRID[:3], omega, values, REGULARIZATION_RAD_S,
                          dict(scope="Conditional_Maxwell_calibrated_loss_before_acceptance"))
    check_sources([dll])
    return NativeSignedLoss(SignedLossBackend(dll["path"]), spec)


def freeze(plan):
    training = collected(plan,"grid")
    refinements = collected(plan,"refine")
    measured = {slot_key(r["case"]):r["case"] for r in training}
    keys = list(itertools.product(*GRID))
    assert len(training) == len(measured) == len(keys) == 48
    fits = np.asarray([[measured[k]["samples"][component]["mean"] for component in COMPONENTS] for k in keys])
    values = fits.reshape(*(len(v) for v in GRID),len(COMPONENTS)).tolist()
    comparison = []
    for k in REFINE:
        h = {r["mesh"]:r["case"] for r in refinements if slot_key(r["case"]) == k}
        assert set(h) == {1,2}
        comparison.append(dict(target=k,time=difference(measured[k],h[1]),mesh=difference(h[1],h[2])))
    valid = all(x["time"]["converged"] and x["mesh"]["converged"] for x in comparison)
    rejected = None
    if valid:
        try:
            native = native_map(dict(loss_W=values),plan["compiled_signed_loss_evaluator"])
            for k in keys:
                assert np.max(np.abs(native.evaluate(*k[:3], k[3]*math.pi/30)[:3] -
                    [measured[k]["samples"][f]["mean"] for f in COMPONENTS])) < 1e-9
            native.close()
        except (ValueError,RuntimeError) as err:
            rejected = repr(err)
    ready = bool(valid and rejected is None)
    assert all(previous_attempt(j)[0] == "PENDING" for j in plan["jobs"] if j["phase"]=="blind")
    write_new(LOCK, dict(utc=utc(), manifest=source(PLAN), rotated_anchor=source(ANCHOR_RESULT),
        training_receipts=[x["receipt"] for x in training+refinements],
        regularization_rad_s=REGULARIZATION_RAD_S, axes=GRID, components=COMPONENTS, loss_W=values,
        field_values_hash=canonical_hash(values), time_mesh_checks=comparison,
        passive_native_factory_error=rejected, ready_for_independent_native_points=ready,
        blind_outcomes_opened=False, dynamic_map_accepted=False, G4_pass=False))
    print("H22_SIGNED_LOSS_48_GRID_PRE_HOLDOUT", ready, rejected, LOCK, flush=True)
    if not ready:
        raise SystemExit("Mesh, time or passive loss law gate failed")


def score(plan):
    locked = read(LOCK)
    assert locked["ready_for_independent_native_points"] and not locked["blind_outcomes_opened"]
    assert locked["manifest"] == source(PLAN) and locked["field_values_hash"] == canonical_hash(locked["loss_W"])
    check_sources(locked["training_receipts"])
    raw = collected(plan,"blind")
    assert len(raw) == 8 and {slot_key(entry["case"]) for entry in raw} == set(HOLDOUT)
    law = native_map(locked,plan["compiled_signed_loss_evaluator"])
    residuals = []
    try:
        for case in raw:
            row = case["case"]
            k = slot_key(row)
            expected = np.array([row["samples"][f]["mean"] for f in COMPONENTS])
            predicted = law.evaluate(*k[:3],k[3]*math.pi/30)[:3]
            relative = np.abs(predicted-expected) / np.maximum(expected,1e-4)
            residuals.append(dict(coordinates=k, observed_W=expected.tolist(), predicted_W=predicted.tolist(),
                                  relative_error=relative.tolist(), passed=bool(np.max(relative)<=.05)))
    finally:
        law.close()
    good = all(c["passed"] for c in residuals)
    write_new(RESULT, dict(utc=utc(), model=source(LOCK), independent_native_receipts=[c["receipt"] for c in raw],
        per_component_relative_limit=.05, independent_checks=residuals, conditional_dynamic_loss_accepted=good,
        model_scope="Original H22 task: T 20–120 C, Id ±2 A, Iq ±82 A, speed ±500 rpm",
        real_thermal_validated=False, G4_pass=False))
    atomic_snapshot(PROGRESS, dict(utc=utc(), completed_native_cases=60, total_native_cases=60,
        status="independent_loss_passed" if good else "independent_loss_failed", result=source(RESULT)))
    guard()
    print("H22_SIGNED_LOSS_8_INDEPENDENT_NATIVE", good, RESULT, flush=True)
    if not good:
        raise SystemExit("Independent loss prediction comparison failed")


def run(tag):
    guard()
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    anchor = read(ANCHOR_RESULT)
    assert anchor["manifest"] == source(ANCHORS) and anchor["physical_witness_pass"]
    AUDITS.mkdir(exist_ok=True)
    if not LOCK.exists():
        for phase in ("grid","refine"):
            run_native(plan, tag, phase)
        freeze(plan)
    assert read(LOCK)["ready_for_independent_native_points"]
    run_native(plan, tag, "blind")
    score(plan)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    a = p.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
