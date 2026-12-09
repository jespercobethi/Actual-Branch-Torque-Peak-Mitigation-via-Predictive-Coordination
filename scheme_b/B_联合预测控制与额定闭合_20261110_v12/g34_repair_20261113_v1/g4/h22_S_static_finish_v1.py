"""Close the V20 H22 static experiment using the frozen training and holdout coordinates."""
import argparse
from collections import defaultdict
import itertools
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import W34, guard, read, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_collect_staggered_training_v1 import row_key
from g4_native_queue_runner_v3 import (
    GIB, atomic_snapshot, audit_completed_job, available_to_start, check_sources,
    live_resources, previous_attempt, run as native_run, source, write_new,
)
from g4_native_storage_plan_v3 import footprint
from h22_fullsuite_new_location_v1 import NEW
from h22_S_v20_training_gap_batch_v1 import BATCH_RESULT, MANIFEST as FIRST_BATCH, verified_prerequisites
from h22_S_v20_verified_field_coverage_v1 import COLD


PLAN = NEW / "S_release/h22_S_static_completion_manifest_v1.json"
GROUP_TRAIN = "H22_STATIC_TRAIN"
GROUP_ANGLE = "H22_STATIC_HELD_ANGLE"
GROUP_TEMP = "H22_STATIC_HELD_T80"
GROUPS = (GROUP_TRAIN, GROUP_ANGLE, GROUP_TEMP)
TRAIN = NEW / "S_release/h22_S_static_training_all792.json"
HOLD = NEW / "S_release/h22_S_static_holdout_all141.json"
LOCK = NEW / "S_release/h22_S_static_model_sealed_before_holdout.json"
PROGRESS = NEW / "logs/S_static_completion_live.json"


def folder_bytes(job):
    return sum(footprint(Path(job[k]).parent)["rounded_4KiB_bytes"] for k in ("native_result", "watchdog_result"))


def prepare():
    guard()
    verified_prerequisites()
    old, first, achieved = map(read, (COLD, FIRST_BATCH, BATCH_RESULT))
    check_sources(first["source_manifest"] + achieved["new_native_receipts"])
    assert achieved["manifest"] == source(FIRST_BATCH) and achieved["measured_count"] == 500
    assert not achieved["blind_outcomes_read"]
    frozen = read(old["freeze_plan"]["path"])
    layout = read(frozen["prior_coordinate_rank_proposal"]["path"])
    check_sources([old["freeze_plan"], frozen["prior_coordinate_rank_proposal"]])
    assert frozen["holdout_coordinates_disjoint_from_known_static_observations_and_training"]
    assert all(previous_attempt(j)[0] == "PENDING" for j in old["jobs"]
               if j["tilt_deg"] == 20 and j["group"].endswith("holdout"))
    rows = achieved["measured_table"]
    missing = first["remaining_after_all_six_jobs"]
    angles = [dict(r, tilt_deg=20) for r in frozen["fresh_angle_holdouts_each_motor"]]
    warm = [dict(r, tilt_deg=20, temperature_C=80) for r in frozen["fresh_T80_holdouts_each_motor"]]
    expected = {row_key(dict(r, tilt_deg=20, temperature_C=T)) for r, T in itertools.product(
        layout["training_coordinates_each_temperature_and_motor"], (20, 120))}
    assert len(missing) == 292 and len(rows) == 500 and len(expected) == 792
    assert {row_key(r) for r in rows + missing} == expected
    assert len(angles) == 96 and len(warm) == 45
    hold = {row_key(r) for r in angles + warm}
    assert len(hold) == 141 and hold.isdisjoint(expected)
    wdg = first["jobs"][0]["watchdog"]
    assert all(j["watchdog"] == wdg for j in first["jobs"])
    source_bytes_per_coordinate = max(folder_bytes(j)/j["points"] for j in first["jobs"])
    forecast = round(1.35 * source_bytes_per_coordinate * (len(missing)+len(hold)))
    local_present = footprint(NEW)["rounded_4KiB_bytes"]
    workspace_present = footprint(W34)["rounded_4KiB_bytes"]
    model_ceiling = (math.ceil((local_present + forecast) / GIB) + 1) * GIB
    budget = dict(prior_peak_bytes_per_point=source_bytes_per_coordinate, estimated_incremental_bytes=forecast,
                  current_new_h22_rounded_bytes=local_present, new_location_cap_bytes=model_ceiling,
                  current_G34_rounded_bytes=workspace_present, G34_all_models_cap_bytes=30*GIB)
    assert workspace_present + (model_ceiling - local_present) + GIB <= 30*GIB, budget
    groups = {GROUP_TRAIN: missing, GROUP_ANGLE: angles, GROUP_TEMP: warm}
    jobs = []
    for group, code in zip(GROUPS, ("train", "angle", "temp"), strict=True):
        planes = defaultdict(list)
        for r in sorted(groups[group], key=row_key):
            planes[r["temperature_C"]].append({k: r[k] for k in ("id_A", "iq_A", "angle_deg")})
        for batch in range(max((len(v)+7)//8 for v in planes.values())):
            for T, points in sorted(planes.items()):
                chunk = points[8*batch:8*(batch+1)]
                if not chunk:
                    continue
                ident = f"h22a_Sstatic_{code}_T{T}_b{batch:02d}"
                f = NEW / "model_jobs" / f"{ident}.json"
                write_new(f, dict(label=ident, tilt_deg=20, temperature_C=T, steel_mm=5, gap_mm=.5,
                                  points=chunk, native_cores=1, purpose=group))
                jobs.append(dict(label=ident, group=ident, phase=group, tilt_deg=20, temperature_C=T, kind="static",
                    points=len(chunk), mesh_level=1, params=source(f), watchdog=wdg,
                    native_result=str(NEW / "models" / ident / "worker_result.json"),
                    watchdog_result=str(NEW / "control" / ident / "watchdog_result.json")))
    write_new(PLAN, dict(schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), jobs=jobs,
        groups={job["group"]: 1 for job in jobs},
        phase_job_counts={group: sum(j["phase"] == group for j in jobs) for group in GROUPS},
        source_manifest=first["source_manifest"] + [source(FIRST_BATCH), source(BATCH_RESULT), source(Path(__file__)),
                                                   old["freeze_plan"], frozen["prior_coordinate_rank_proposal"]],
        independently_reused_sources=achieved["new_native_receipts"],
        immutable_grid=frozen["prior_coordinate_rank_proposal"], immutable_blind_coordinates=old["freeze_plan"],
        model_design_id=rows[0]["design_id"], initial_training=source(BATCH_RESULT),
        storage_projection=budget, train_points_required=292, independent_holdout_points_required=141,
        holdout_needs_sealed_model=str(LOCK), S_model_release=False, G4_pass=False))
    guard()
    print("H22_S_NATIVE_STATIC_REGISTERED_TRAIN_292_HOLD_141", len(jobs), budget, PLAN, flush=True)


def complete(tag, fetch_holdouts):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    verified_prerequisites()
    p = read(PLAN)
    check_sources(p["source_manifest"] + p["independently_reused_sources"])
    training = read(p["initial_training"]["path"])
    if fetch_holdouts:
        from h22_S_static_model_qualify_v1 import verify_sealed_model
        lock_ref = verify_sealed_model(LOCK)
        codes = (GROUP_ANGLE, GROUP_TEMP)
        by_key = {}
        dest = HOLD
    else:
        lock_ref = None
        codes = (GROUP_TRAIN,)
        by_key = {row_key(r): r for r in training["measured_table"]}
        dest = TRAIN
        assert not LOCK.exists()
    assert not dest.exists()
    me = [j for j in p["jobs"] if j["phase"] in codes]
    baseline = live_resources()
    all_receipts = []
    scope = "held_out" if fetch_holdouts else "remaining_training"
    checkpoints = NEW / "S_release" / "static_completion_readbacks"
    checkpoints.mkdir(exist_ok=True)
    count = 0
    for job in me:
        atomic_snapshot(PROGRESS, dict(utc=utc(), scope=scope, status="running", completed_jobs=len(all_receipts),
            scheduled_jobs=len(me), completed_points_in_this_stage=count, active_label=job["label"]))
        try:
            work_state = previous_attempt(job)[0]
            if work_state == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                limit = p["storage_projection"]["new_location_cap_bytes"]
                if footprint(NEW)["rounded_4KiB_bytes"] + .11*GIB > limit:
                    raise RuntimeError("H22 model location reached its measured-footprint allowance")
                native_run(PLAN, tag + "_" + job["label"], [job["group"]], workers=1, max_new=1)
            else:
                assert work_state == "COMPLETED", (job["label"], work_state)
            assert previous_attempt(job)[0] == "COMPLETED"
            assessed = audit_completed_job(job)
            setup = check_project(job)
            assert assessed["passed"] and len(assessed["rows"]) == job["points"] == len(setup["native_profiles"])
            for row in assessed["rows"]:
                k = row_key(row)
                assert k not in by_key and row["design_id"] == p["model_design_id"]
                by_key[k] = row
            proof = checkpoints / f"{job['label']}.json"
            payload = dict(input=job["params"], validated_native_length=len(assessed["rows"]), native_setup=setup,
                           measured_rows=assessed["rows"], filed_under=job["phase"], formal_S_release=False)
            if proof.exists():
                assert read(proof) == payload
            else:
                write_new(proof, payload)
            all_receipts.append(source(proof))
            count += job["points"]
        except (Exception, SystemExit) as exc:
            atomic_snapshot(PROGRESS, dict(utc=utc(), scope=scope, status="stopped_with_evidence_preserved",
                completed_jobs=len(all_receipts), scheduled_jobs=len(me), completed_points_in_this_stage=count,
                blocked_at=job["label"], error=repr(exc)))
            raise
    assert len(by_key) == (141 if fetch_holdouts else 792)
    assert count == (141 if fetch_holdouts else 292)
    write_new(dest, dict(utc=utc(), scope=scope, manifest=source(PLAN), preregistered_model=lock_ref,
        initial_training=p["initial_training"], completed_jobs=all_receipts,
        measured_rows=list(by_key.values()), measured_count=len(by_key), signed_input_points_verified=True,
        model_holdout_certification=False, G4_pass=False))
    atomic_snapshot(PROGRESS, dict(utc=utc(), scope=scope, status="complete", completed_jobs=len(all_receipts),
        scheduled_jobs=len(me), completed_points_in_this_stage=count, checkpoint=source(dest)))
    guard()
    print("H22_S_NATIVE_STATIC_POINTS_DONE", scope, count, dest, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument("--prepare", action="store_true")
    m.add_argument("--train")
    m.add_argument("--holdout")
    a = p.parse_args()
    if a.prepare:
        prepare()
    else:
        complete(a.train or a.holdout, fetch_holdouts=bool(a.holdout))
