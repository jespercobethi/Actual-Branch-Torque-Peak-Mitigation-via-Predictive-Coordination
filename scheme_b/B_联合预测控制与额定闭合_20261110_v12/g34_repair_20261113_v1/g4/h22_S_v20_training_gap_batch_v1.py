"""Register and solve the first conditioning-focused batch for the H22 S task."""
import argparse
from collections import Counter
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, sha, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_collect_staggered_training_v1 import row_key
from g4_fit_native_coenergy_v3 import PROTOCOL, measured_features
from g4_native_queue_runner_v3 import (
    GIB, audit_completed_job, available_to_start, check_sources, live_resources,
    previous_attempt, run as native_run, source, write_new,
)
from g4_native_storage_plan_v3 import footprint
from h22_initial_protocol_v1 import edit
from h22_fullsuite_signed_map_probe_v1 import EXT, NEW, PLAN, SQ
from h22_S_v20_verified_field_coverage_v1 import COLD, SNAPSHOT


MANIFEST = NEW / "S_release/h22_S_field_training_first_batch_manifest.json"
SIGNED = NEW / "S_release/h22_signed_map_32_probe_summary.json"
BATCH_RESULT = NEW / "S_release/h22_S_field_training_first_batch_result.json"
ALLOWANCE = 0.14 * GIB


def choose_rows(existing, missing, terms, protocol, count):
    # The three normalized observation rows per coordinate are geometry-free.
    # Pass dummy outputs so the determinant criterion cannot use field values.
    rows = [dict(r, lambda_dq_Wb=[0, 0], Te_Nm=0) for r in existing + missing]
    matrix, _ = measured_features(rows, terms, protocol)
    scale = np.asarray([protocol["flux_RMS_scale_Wb"]] * 2 + [protocol["torque_RMS_scale_Nm"]])
    matrix /= scale[None, :, None]
    norm = np.linalg.norm(matrix.reshape(-1, len(terms)), axis=0)
    assert (norm > 0).all()
    matrix /= norm
    known, candidates = np.split(matrix, [len(existing)])
    start = known.reshape(-1, len(terms))
    # A small ridge regularizes the criterion only. It is not a fit penalty.
    covariance = np.linalg.inv(start.T @ start + 1e-8 * np.eye(len(terms)))
    selected = []
    available = list(range(len(candidates)))
    for _ in range(count):
        expanded = candidates[available]
        scores = np.linalg.slogdet(np.eye(3) + (expanded @ covariance) @ expanded.transpose(0, 2, 1))[1]
        index = available.pop(int(np.argmax(scores)))
        sample = candidates[index]
        upper = covariance @ sample.T
        covariance -= upper @ np.linalg.solve(np.eye(3) + sample @ upper, upper.T)
        covariance = (covariance + covariance.T) / 2
        selected.append(index)
    finish = np.concatenate([known, candidates[selected]]).reshape(-1, len(terms))
    result = dict(terms=len(terms), number_of_added_points=len(selected),
                  condition_existing=float(np.linalg.cond(start)),
                  condition_if_selected_points_are_solved=float(np.linalg.cond(finish)))
    return [missing[i] for i in selected], result


def prepare():
    guard()
    snapshot = read(SNAPSHOT)
    check_sources(snapshot["loaded_sources"])
    coverage = snapshot["measured_table"]
    missing = sorted(snapshot["predeclared_missing_coordinates"], key=row_key)
    assert len(coverage) == 452 and len(missing) == 340
    assert not snapshot["old_blind_holdout_outputs_opened"]
    assert set(map(row_key, coverage)).isdisjoint(map(row_key, missing))
    origin = read(COLD)
    frozen_grid = read(origin["freeze_plan"]["path"])
    layout = read(frozen_grid["prior_coordinate_rank_proposal"]["path"])
    check_sources([origin["freeze_plan"], frozen_grid["prior_coordinate_rank_proposal"]])
    protocol = read(PROTOCOL)
    largest_basis = max(layout["family_terms"], key=lambda row: len(row["terms"]))
    terms = [tuple(t) for t in largest_basis["terms"]]
    endpoints = (20, 120)
    selected, improvement = {}, {}
    for T in endpoints:
        selected[T], improvement[T] = choose_rows(
            [r for r in coverage if r["temperature_C"] == T],
            [r for r in missing if r["temperature_C"] == T], terms, protocol, count=24)
    blind = (frozen_grid["fresh_angle_holdouts_each_motor"] +
             [dict(r, temperature_C=80) for r in frozen_grid["fresh_T80_holdouts_each_motor"]])
    holdout_keys = {row_key(dict(r, tilt_deg=20)) for r in blind}
    assert len(holdout_keys) == 141
    assert holdout_keys.isdisjoint(map(row_key, coverage + missing))
    signed_plan = read(EXT)
    check_sources(signed_plan["source_manifest"])
    for job in signed_plan["jobs"]:
        args = read(job["params"]["path"])
        assert holdout_keys.isdisjoint(
            row_key(dict(r, tilt_deg=20, temperature_C=args["temperature_C"])) for r in args["points"])

    worker_wide = HERE / "h22_fullsuite_signed_static_worker_v1.py"
    watchdog_wide = HERE / "h22_fullsuite_signed_static_watchdog_v1.py"
    worker = HERE / "h22_S_v20_training_worker_v1.py"
    watchdog = HERE / "h22_S_v20_training_watchdog_v1.py"
    w = edit(worker_wide, worker, [
        ("assert math.hypot(id_A,iq_A)<=150 and -65<=id_A<=0 and abs(iq_A)<=140",
         "assert math.hypot(id_A,iq_A)<=83 and abs(id_A)<=2 and abs(iq_A)<=82"),
    ])
    v = edit(watchdog_wide, watchdog, [(worker_wide.name, worker.name)])
    jobs = []
    for block in range(3):
        for T in endpoints:
            points = [{k: r[k] for k in ("id_A", "iq_A", "angle_deg")} for r in selected[T][8*block:8*(block+1)]]
            label = f"h22a_Strain_V20_T{T}_b{block}"
            planned = NEW / "model_jobs" / f"{label}.json"
            write_new(planned, dict(label=label, tilt_deg=20, temperature_C=T, steel_mm=5,
                                    gap_mm=.5, points=points, purpose="H22_S_original_task_field_training", native_cores=1))
            jobs.append(dict(kind="static", label=label, group=label, tilt_deg=20, temperature_C=T,
                             mesh_level=1, params=source(planned), watchdog=v, points=len(points),
                             native_result=str(NEW / "models" / label / "worker_result.json"),
                             watchdog_result=str(NEW / "control" / label / "watchdog_result.json")))
    selected_keys = {row_key(r) for items in selected.values() for r in items}
    present = footprint(NEW)["rounded_4KiB_bytes"]
    remaining = [r for r in missing if row_key(r) not in selected_keys]
    assert len(selected_keys) == 48 and len(remaining) == 292
    write_new(MANIFEST, dict(
        schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), jobs=jobs, groups={r["group"]: 1 for r in jobs},
        source_manifest=signed_plan["source_manifest"] + [source(r) for r in
            (EXT, SNAPSHOT, COLD, PROTOCOL, worker_wide, watchdog_wide, Path(__file__))] + [w, v] +
            [origin["freeze_plan"], frozen_grid["prior_coordinate_rank_proposal"]],
        independently_reused_sources=[], selected_coordinate_provenance=source(SNAPSHOT),
        previous_covered_count=len(coverage), remaining_after_all_six_jobs=remaining,
        criterion="Greedy log-determinant in the largest predeclared basis, 24 coordinates per endpoint.",
        conditioning=improvement, kept_unopened_blind_coordinate_count=len(holdout_keys),
        blind_outcomes_read=False, scheduled_after=source(EXT),
        budget=dict(present_rounded_bytes=present, forecast_batch_bytes=int(len(jobs)*ALLOWANCE),
                    prospective_new_location_cap_bytes=2*GIB, free_E_floor_bytes=30*GIB),
        S_trajectories_run=0, G4_pass=False))
    print("H22_NARROW_TRAINING_FIRST_48_PREPARED", improvement, MANIFEST, flush=True)
    guard()


def verified_prerequisites():
    thermal = read(SQ)
    assert thermal["inputs"] == source(PLAN) and thermal["conditional_electromagnetic_five_new_native_points_pass"]
    assert thermal["conditional_thermal_pass"]
    check_sources([thermal["thermal"]])
    signed = read(SIGNED)
    entries = signed["native_result"]
    check_sources(entries)
    assert signed["verified_point_count"] == 32 and len(entries) == 4
    for job, row in zip(read(EXT)["jobs"], entries, strict=True):
        receipt = read(row["path"])
        assert receipt["inputs"] == job["params"]
        assert receipt["independent_static_readback"]["passed"]
        assert len(receipt["independent_static_readback"]["rows"]) == job["points"]


def run(tag):
    guard()
    if not re.fullmatch("[A-Za-z0-9_]+", tag):
        raise ValueError("Invalid tag")
    verified_prerequisites()
    plan = read(MANIFEST)
    check_sources(plan["source_manifest"])
    snapshot = read(SNAPSHOT)
    rows = {row_key(r): r for r in snapshot["measured_table"]}
    assert len(rows) == plan["previous_covered_count"]
    receipts = []
    baseline = live_resources()
    for job in plan["jobs"]:
        state, _ = previous_attempt(job)
        if state == "PENDING":
            resources = live_resources()
            reason, _ = available_to_start(resources, baseline, [])
            if reason:
                raise RuntimeError(reason)
            if footprint(NEW)["rounded_4KiB_bytes"] + ALLOWANCE > 2*GIB:
                raise RuntimeError("H22 new model location allowance reached")
            native_run(MANIFEST, tag + "_" + job["label"], [job["group"]], workers=1, max_new=1)
        else:
            assert state == "COMPLETED", (job["label"], state)
        checked = audit_completed_job(job)
        configured = check_project(job)
        assert checked["passed"] and len(checked["rows"]) == len(configured["native_profiles"]) == job["points"]
        for row in checked["rows"]:
            assert row["design_id"] == snapshot["physical_stator_rotor_winding_and_material_configuration_id"]
            key = row_key(row)
            assert key not in rows
            rows[key] = row
        audit = NEW / "S_release" / (job["label"] + "_verified.json")
        evidence = dict(inputs=job["params"], independent_static_readback=checked,
                        saved_native_settings=configured, formal_S_release=False)
        if audit.exists():
            assert read(audit) == evidence
        else:
            write_new(audit, evidence)
        receipts.append(source(audit))
    reached = Counter(row["temperature_C"] for row in rows.values())
    assert len(rows) == 500 and len(receipts) == 6
    write_new(BATCH_RESULT, dict(utc=utc(), manifest=source(MANIFEST), signed_probe=source(SIGNED),
        thermal_summary=source(SQ), new_native_receipts=receipts, measured_count=len(rows),
        new_native_points=48, temperature_counts=reached, remaining_training_points=292,
        measured_table=list(rows.values()), blind_outcomes_read=False, S_trajectories_run=0, G4_pass=False))
    print("H22_S_TRAINING_500_VERIFIED", reached, BATCH_RESULT, flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    args = parser.parse_args()
    if args.prepare:
        prepare()
    else:
        run(args.tag)
