"""Versioned M5 zero-q continuation (v2c): reuses passed v2 scouts, preserves prior v2/v2b Case 3 attempts, resumes as r3."""
import argparse
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot, available_to_start, check_sources, live_resources, previous_attempt, source, write_new,
)
from h22_fullsuite_new_location_v1 import NEW
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_precision_runner_v1 import audit_completed_job, run as native_run
from h22_S_zero_q_spatial_refinement_v1 import OUT as M4_OUT
from h22_S_zero_q_m5_band7200_v2 import (
    BUILDER_V2, PLAN as M5_V2_PLAN, SCOUTS as M5_V2_SCOUTS, WATCHDOG_V2, WORKER_V2,
)
from h22_S_zero_q_m5_band7200_v2b import PLAN as M5_V2B_PLAN
from h22_S_dynamic_loss_experiment_v3 import slot_key


PLAN = NEW / "S_release/h22_S_zero_q_m5_band7200_manifest_v2c.json"
OUT = NEW / "S_release/h22_S_zero_q_m5_band7200_refinement_result_v2c.json"
PROGRESS = NEW / "logs/S_loss_zero_q_m5_band7200_live_v2c.json"
INTERRUPTED_R2_PROGRESS = NEW / "models/h22a_full_loss_grid_T20_Dp2_Qp0_Rp200_M5_B7200_A3200_r2_zero_q/worker_progress.json"
INTERRUPTED_R2_PARTIAL_WD = NEW / "control/h22a_full_loss_grid_T20_Dp2_Qp0_Rp200_M5_B7200_A3200_r2_zero_q/watchdog_partial.json"


def _dedup_sources(rows):
    seen = {}
    out = []
    for row in rows:
        key = row["path"]
        if key in seen:
            assert seen[key] == row["sha256"], key
            continue
        seen[key] = row["sha256"]
        out.append(row)
    return out


def prepare():
    guard()
    v2b_plan, v2_scouts = map(read, (M5_V2B_PLAN, M5_V2_SCOUTS))
    assert v2_scouts["manifest"] == source(M5_V2_PLAN)
    assert v2_scouts["completed_cases"] == 2 and v2_scouts["all_scouts_pass"]
    check_sources(v2b_plan["source_manifest"])
    r2_prog = read(INTERRUPTED_R2_PROGRESS)
    assert r2_prog["status"] == "RUNNING" and INTERRUPTED_R2_PARTIAL_WD.is_file()

    orders = []
    preserved_interrupted = []
    reused_completed = []
    for item in v2b_plan["precise_targets"]:
        j = dict(item["job"])
        status, _ = previous_attempt(j)
        if status == "COMPLETED":
            assert audit_completed_job(j)["passed"]
            reused_completed.append(j["label"])
            orders.append(dict(item, job=j))
        elif status == "PENDING":
            orders.append(dict(item, job=j))
        else:
            old_params = read(j["params"]["path"])
            assert j["label"].endswith("_r2_zero_q")
            new_label = j["label"][:-len("_r2_zero_q")] + "_r3_zero_q"
            target = NEW / "model_jobs" / f"{new_label}.json"
            write_new(target, dict(
                old_params,
                label=new_label,
                purpose="Same M5 B7200 coordinate resumed after server restart killed daemon job object; prior v2/v2b attempts preserved untouched",
                prior_interrupted_label=j["label"],
            ))
            preserved_interrupted.append(dict(
                interrupted_label=j["label"],
                resumed_label=new_label,
                worker_progress=source(INTERRUPTED_R2_PROGRESS),
                watchdog_partial=source(INTERRUPTED_R2_PARTIAL_WD),
                stop_reason="SERVER_RESTART_TERMINATED_JOB_OBJECT",
            ))
            new_job = dict(
                j,
                label=new_label,
                group=new_label,
                params=source(target),
                native_result=str(NEW / "models" / new_label / "worker_result.json"),
                watchdog_result=str(NEW / "control" / new_label / "watchdog_result.json"),
            )
            assert previous_attempt(new_job)[0] == "PENDING"
            orders.append(dict(item, job=new_job))

    assert len(orders) == 10 and len(reused_completed) == 2 and len(preserved_interrupted) == 1
    jobs = [q["job"] for q in orders]
    sources = _dedup_sources(
        v2b_plan["source_manifest"]
        + [source(f) for f in (M5_V2B_PLAN, INTERRUPTED_R2_PROGRESS, INTERRUPTED_R2_PARTIAL_WD, Path(__file__), BUILDER_V2, WORKER_V2, WATCHDOG_V2)]
    )
    write_new(PLAN, dict(
        v2b_plan,
        utc=utc(),
        jobs=jobs,
        groups={j["group"]: 1 for j in jobs},
        source_manifest=sources,
        preceding_v2b_manifest=source(M5_V2B_PLAN),
        reused_v2_scouts=reused_completed,
        preserved_v2b_interrupted_attempts=preserved_interrupted,
        precise_targets=orders,
        moving_band_segments_full_equivalent=7200,
        unchanged_gate_and_time_step=True,
        original_5pct_field_gate_unchanged=True,
        G4_pass=False,
    ))
    guard()
    print("H22_M5_V2C_BAND7200_PREFLIGHT", len(jobs), "reused=", reused_completed, "resumed=", [x["resumed_label"] for x in preserved_interrupted], PLAN, flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    scouts = read(M5_V2_SCOUTS)
    assert scouts["manifest"] == plan["preceding_v2_manifest"] and scouts["all_scouts_pass"]
    baseline = live_resources()
    selected = list(plan["precise_targets"])
    recovered = {}
    for x in selected:
        j = x["job"]
        label = j["label"]
        live = dict(utc=utc(), phase="remaining_v2c", planned_cases=len(selected), completed_cases=len(recovered), active_label=label)
        atomic_snapshot(PROGRESS, dict(live, status="running"))
        try:
            if previous_attempt(j)[0] == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                try:
                    native_run(PLAN, tag + "_" + label, [j["group"]], workers=1, max_new=1)
                except SystemExit:
                    if previous_attempt(j)[0] != "COMPLETED":
                        raise
            assert previous_attempt(j)[0] == "COMPLETED"
            native = audit_completed_job(j)
            saved = check_saved_decimal(j)
            row = native["loss"]
            old = x["earlier"]["case"]
            assert slot_key(row) == slot_key(old) == tuple(x["at"])
            assert row["time_step_s"] == old["time_step_s"]
            delta = difference(old, row)
            recovered[tuple(x["at"])] = dict(
                job=j, case=row, saved=saved, mesh_comparison=delta,
                passed=bool(native["passed"] and delta["converged"])
            )
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(live, status="stopped_with_evidence_preserved", blocked_at=label, error=repr(err)))
            raise

    assert len(recovered) == len(selected) == 10
    result = []
    for a in read(M4_OUT)["coordinate_evidence"]:
        new = recovered.get(tuple(a["coordinate"]))
        if new is not None:
            a = dict(a, attempts=a["attempts"] + [new], selected=new["job"] if new["passed"] else None)
        result.append(a)
    accepted = sum(x["selected"] is not None for x in result)
    allowed = accepted == 16
    write_new(OUT, dict(
        utc=utc(), manifest=source(PLAN), completed_cases=16, exact_accepted_coordinates=accepted,
        coordinate_evidence=result, all_zero_q_gates_pass=allowed, prior_result=source(M4_OUT),
        v2_scouts_receipt=source(M5_V2_SCOUTS),
        preserved_v1_scouts=plan["preserved_v1_failed_scouts_receipt"],
        preserved_v2_failed_attempts=plan["preserved_failed_attempts"],
        preserved_v2b_interrupted_attempts=plan["preserved_v2b_interrupted_attempts"],
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), phase="remaining_v2c", status="complete" if allowed else "completed_with_gate_failures",
        completed_cases=len(recovered), planned_cases=len(selected), admitted=accepted, result=source(OUT),
    ))
    guard()
    print("H22_M5_V2C_BAND7200_RESULT", allowed, OUT, flush=True)
    if not allowed:
        raise SystemExit(1)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    mode = a.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--continuation-tag")
    p = a.parse_args()
    if p.prepare:
        prepare()
    else:
        run(p.continuation_tag)
