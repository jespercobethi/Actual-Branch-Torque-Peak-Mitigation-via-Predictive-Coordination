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
from h22_S_loss_zero_q_repair_v1 import PLAN as ZERO_PLAN, OUT as ZERO_RESULT, RUNNER as INTERVAL_RUNNER


PLAN = NEW / "S_release/h22_S_loss_grid_manifest_v4.json"
LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v4.json"
RESULT = NEW / "S_release/h22_S_loss_grid_validation_v4.json"
PROGRESS = NEW / "logs/S_loss_grid_live_v4.json"
AUDITS = NEW / "S_release/loss_grid_readback_v4"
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
    original = NEW / "S_release/h22_S_loss_grid_manifest_v3.json"
    p=read(original)
    check_sources(p["source_manifest"])
    zero=read(ZERO_RESULT)
    assert zero["manifest"]==source(ZERO_PLAN) and zero["zero_q_witness_numerically_passed"]
    origin=read(ZERO_PLAN)
    check_sources(origin["source_manifest"])
    pilot,=origin["jobs"]
    assert previous_attempt(pilot)[0]=="COMPLETED"
    allowed=[]
    new_count=0
    for job in p["jobs"]:
        raw=read(job["params"]["path"])
        point,=raw["points"]
        if job["phase"]!="grid" or point["iq_A"]!=0:
            allowed.append(job)
        elif job==origin["actual_original_job"]:
            allowed.append(pilot)
        else:
            assert previous_attempt(job)[0]=="PENDING",job["label"]
            label=job["label"].replace("_M1_A800","_M2_A1600_zero_q")
            config=NEW/"model_jobs"/f"{label}.json"
            write_new(config,dict(raw,label=label,dt_s=raw["dt_s"]/2,steel_mm=3,gap_mm=.33,
                              purpose="Same registered zero-q point, finer native grid and step"))
            allowed.append(dict(job,label=label,group=label,params=source(config),mesh_level=2,
                native_result=str(NEW/"models"/label/"worker_result.json"),
                watchdog_result=str(NEW/"control"/label/"watchdog_result.json")))
            new_count+=1
    assert new_count==15 and len(allowed)==60
    assert all(j1["phase"]==j2["phase"] and slot_key(dict(read(j1["params"]["path"])["points"][0], temperature_C=j1["temperature_C"]))
                ==slot_key(dict(read(j2["params"]["path"])["points"][0], temperature_C=j2["temperature_C"]))
                for j1,j2 in zip(p["jobs"],allowed,strict=True))
    confirmed = [j for j in allowed if previous_attempt(j)[0]=="COMPLETED"]
    from h22_S_loss_interval_runner_v1 import audit_completed_job
    assert len(confirmed)>=9 and all(audit_completed_job(j)["passed"] for j in confirmed)
    p["source_manifest"] += origin["source_manifest"] + [source(original),source(ZERO_PLAN),source(ZERO_RESULT),
                              source(INTERVAL_RUNNER),source(Path(__file__))]
    write_new(PLAN,dict(p,utc=utc(),jobs=allowed,groups={j["group"]:1 for j in allowed},
        parent_manifest=source(original),same_60_coordinates=True,zero_q_witness=source(ZERO_RESULT),
        original_failed_raw_preserved=True,reused_completed_native_runs=len(confirmed),
        field_balance_relative_limit=.05,
        repair="Interval current/flux work audit; zero-q nodes use finer native solution."))
    print("H22_COMPLETE_LOSS_GRID_RECOVERY_PREPARED",len(confirmed), PLAN,flush=True)
    guard()


def run_native(plan, tag, phase):
    from h22_S_loss_interval_runner_v1 import audit_completed_job, run as native_run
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
