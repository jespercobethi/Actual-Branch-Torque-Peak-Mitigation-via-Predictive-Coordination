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
from g34_common import guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_fit_native_coenergy_v3 import canonical_hash
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot, available_to_start, check_sources, live_resources,
    previous_attempt, source, write_new,
)
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_second_speed_v1 import PLAN as ANCHORS, OUT as ANCHOR_RESULT
from h22_fullsuite_new_location_v1 import NEW


PLAN = NEW / "S_release/h22_S_loss_grid_manifest_v3.json"
LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v3.json"
RESULT = NEW / "S_release/h22_S_loss_grid_validation_v3.json"
PROGRESS = NEW / "logs/S_loss_grid_live_v3.json"
AUDITS = NEW / "S_release/loss_grid_readback_v3"
GRID = ((20, 120), (-2, 2), (-82, 0, 82), (-500, -200, 200, 500))
HOLDOUT = tuple((80, 0, 41*sign_current, speed*direction)
                for speed, direction, sign_current in itertools.product((100, 350), (-1, 1), (-1, 1)))
REFINE = ((20, -2, -82, -500), (120, 2, 82, 500))
COMPONENTS = ("PM_eddy_W", "stator_core_W", "rotor_core_W")
REGULARIZATION_RAD_S = 2.5
CPP_PROOF = NEW / "S_release/contact_port_v1/contact_software_only_proof.json"


def slot_key(row):
    return tuple(row[k] for k in ("temperature_C", "id_A", "iq_A", "rpm"))


def prepare():
    guard()
    original = NEW / "S_release/h22_S_loss_grid_manifest_v2.json"
    planned = read(original)
    check_sources(planned["source_manifest"])
    assert all(previous_attempt(j)[0] == "PENDING" for j in planned["jobs"])
    assert len(planned["jobs"]) == 60 and not planned["dynamic_loss_model_fitted_here"]
    compile_receipt = planned["compiled_signed_loss_evaluator"]
    check_sources([compile_receipt])
    binary = read(compile_receipt["path"])
    assert binary["actual_exit_code"] == 0
    dll = binary["dll"]
    check_sources([dll])
    assert Path(dll["path"]).suffix.lower() == ".dll"
    planned["source_manifest"] += [source(original), source(Path(__file__)), compile_receipt, dll]
    write_new(PLAN, dict(planned, utc=utc(), previous_manifest=source(original),
        native_component_order=list(COMPONENTS),
        same_preregistered_field_points=True, compiled_signed_loss_evaluator=dll,
        compiled_evaluator_receipt=compile_receipt,
        reason="Bind the verified DLL and its compile receipt separately before interpreting native loss components."))
    print("H22_SIGNED_LOSS_GRID_SAME_COORDINATES_WITH_NATIVE_COMPONENT_ORDER", PLAN, flush=True)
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
