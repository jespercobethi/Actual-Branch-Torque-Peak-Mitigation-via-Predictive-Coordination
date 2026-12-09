"""Versioned M5 zero-q refinement using band_sides=7200 while preserving all v1 files & 5% gate untouched."""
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
from h22_S_zero_q_spatial_refinement_v1 import PLAN as M4_PLAN, OUT as M4_OUT
from h22_S_zero_q_m5_refinement_v1 import PLAN as M5_V1_PLAN, SCOUTS as M5_V1_SCOUTS
from h22_S_dynamic_loss_experiment_v3 import slot_key


PLAN = NEW / "S_release/h22_S_zero_q_m5_band7200_manifest_v2.json"
SCOUTS = NEW / "S_release/h22_S_zero_q_m5_band7200_scouts_result_v2.json"
OUT = NEW / "S_release/h22_S_zero_q_m5_band7200_refinement_result_v2.json"
PROGRESS = NEW / "logs/S_loss_zero_q_m5_band7200_live_v2.json"

BUILDER_V2 = HERE / "g4_sector_motion_builder_band7200_v2.py"
WORKER_V2 = HERE / "h22_S_loss_precision_band7200_worker_v2.py"
WATCHDOG_V2 = HERE / "h22_S_loss_precision_band7200_watchdog_v2.py"


def worst_mesh(item):
    return max(item["attempts"][-1]["mesh_comparison"]["loss_mean_relative"].values())


def prepare():
    guard()
    previous, result = map(read, (M4_PLAN, M4_OUT))
    assert result["manifest"] == source(M4_PLAN) and result["completed_cases"] == 16
    assert not result["all_zero_q_gates_pass"]
    v1_scouts = read(M5_V1_SCOUTS)
    assert not v1_scouts["all_scouts_pass"]
    check_sources(previous["source_manifest"])
    remaining = [item for item in result["coordinate_evidence"] if item["selected"] is None]
    assert len(remaining) == 10 and result["exact_accepted_coordinates"] == 6
    worst_field = max(remaining, key=lambda x: x["attempts"][-1]["case"]["field_balance_relative"])
    worst_spatial = max(remaining, key=worst_mesh)
    assert worst_field["coordinate"] != worst_spatial["coordinate"]
    scouts = {tuple(worst_field["coordinate"]), tuple(worst_spatial["coordinate"])}
    ordered = [worst_field, worst_spatial] + [item for item in remaining if tuple(item["coordinate"]) not in scouts]
    b_src, w_src, v_src = map(source, (BUILDER_V2, WORKER_V2, WATCHDOG_V2))
    orders = []
    for item in ordered:
        last = item["attempts"][-1]
        old = last["job"]
        p = read(old["params"]["path"])
        assert old["mesh_level"] == 4 and p["steel_mm"] == 1.55 and p["gap_mm"] == .14
        assert round((.08 * 500 / abs(p["points"][0]["rpm"])) / p["dt_s"]) == 3200
        key = slot_key(last["case"])
        assert key == tuple(item["coordinate"]) and key[2] == 0
        label = old["label"].split("_M4_")[0] + "_M5_B7200_A3200_zero_q"
        target = NEW / "model_jobs" / f"{label}.json"
        write_new(target, dict(
            p, label=label, steel_mm=1.25, gap_mm=.10, band_sides=7200,
            purpose="Same M4 coordinate, geometry and time step; M5 spatial grid with band_sides=7200 per Route A verification"
        ))
        j = dict(
            old, label=label, group=label, mesh_level=5, params=source(target), watchdog=v_src,
            native_result=str(NEW / "models" / label / "worker_result.json"),
            watchdog_result=str(NEW / "control" / label / "watchdog_result.json")
        )
        orders.append(dict(at=key, earlier=last, job=j, scout=key in scouts))
    jobs = [q["job"] for q in orders]
    write_new(PLAN, dict(
        previous, utc=utc(), jobs=jobs, groups={j["group"]: 1 for j in jobs},
        source_manifest=previous["source_manifest"] + [
            source(f) for f in (M4_PLAN, M4_OUT, M5_V1_PLAN, M5_V1_SCOUTS, Path(__file__))
        ] + [b_src, w_src, v_src],
        M4_result=source(M4_OUT),
        preserved_v1_failed_scouts_receipt=source(M5_V1_SCOUTS),
        precise_targets=orders,
        scout_coordinates=list(sorted(scouts)),
        scout_selection="Largest measured M4 field residual and largest measured M3-to-M4 loss difference",
        moving_band_segments_full_equivalent=7200,
        unchanged_gate_and_time_step=True,
        original_5pct_field_gate_unchanged=True,
        G4_pass=False
    ))
    guard()
    print("H22_M5_V2_BAND7200_PREFLIGHT", len(jobs), sorted(scouts), PLAN, flush=True)


def run(tag, scout_only):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    if not scout_only:
        existing = read(SCOUTS)
        assert existing["manifest"] == source(PLAN) and existing["all_scouts_pass"]
    baseline = live_resources()
    stage = "scouts" if scout_only else "remaining"
    selected = [x for x in plan["precise_targets"] if x["scout"] or not scout_only]
    recovered = {}
    for x in selected:
        j = x["job"]
        label = j["label"]
        live = dict(utc=utc(), phase=stage, planned_cases=len(selected), completed_cases=len(recovered), active_label=label)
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
    if scout_only:
        assert len(recovered) == 2
        allowed = all(row["passed"] for row in recovered.values())
        write_new(SCOUTS, dict(
            utc=utc(), manifest=source(PLAN), completed_cases=2, all_scouts_pass=allowed,
            results=list(recovered.values()), preserved_v1_scouts=plan["preserved_v1_failed_scouts_receipt"], G4_pass=False
        ))
        atomic_snapshot(PROGRESS, dict(
            utc=utc(), phase=stage, status="scouts_complete" if allowed else "scouts_unqualified",
            completed_cases=2, planned_cases=2, result=source(SCOUTS)
        ))
    else:
        assert len(recovered) == len(plan["precise_targets"])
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
            preserved_v1_scouts=plan["preserved_v1_failed_scouts_receipt"], G4_pass=False
        ))
        atomic_snapshot(PROGRESS, dict(
            utc=utc(), phase=stage, status="complete" if allowed else "completed_with_gate_failures",
            completed_cases=len(recovered), planned_cases=len(selected), admitted=accepted, result=source(OUT)
        ))
    guard()
    print("H22_M5_V2_BAND7200_RESULT", stage, allowed, SCOUTS if scout_only else OUT, flush=True)
    if not allowed:
        raise SystemExit(1)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    phase = a.add_mutually_exclusive_group(required=True)
    phase.add_argument("--prepare", action="store_true")
    phase.add_argument("--scouts-tag")
    phase.add_argument("--continuation-tag")
    p = a.parse_args()
    if p.prepare:
        prepare()
    else:
        run(p.scouts_tag or p.continuation_tag, bool(p.scouts_tag))
