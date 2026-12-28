"""Lossless additive continuation (v5b) for the remaining 2 H22 blind loss holdouts.

Preserves all original v5 manifests, pre-holdout locked model, 58 completed
readbacks, and the #7 watchdog-crash attempt untouched. Re-runs #7 under a new
label (_r2) and completes #8 using h22_S_loss_grid_watchdog_v2.py (with
g4_memory_monitor_v1.memory_sample), keeping the original 5% field-balance and
5% holdout prediction gates strictly unchanged, then writes the downstream
validation receipt h22_S_loss_grid_validation_v5.json bound to the untouched
pre-holdout locked model.
"""
import argparse
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from g34_common import guard, read, utc
from g4_fit_native_coenergy_v3 import canonical_hash
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot, available_to_start, check_sources, live_resources,
    previous_attempt, source, write_new,
)
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_second_speed_v1 import PLAN as ANCHORS, OUT as ANCHOR_RESULT
from h22_fullsuite_new_location_v1 import NEW
from h22_S_dynamic_loss_experiment_v5 import (
    AUDITS, COMPONENTS, GRID, HOLDOUT, LOCK, PLAN as ORIG_PLAN, RESULT,
    native_map, slot_key,
)


PLAN = NEW / "S_release/h22_S_loss_grid_manifest_v5b.json"
PROGRESS = NEW / "logs/S_loss_grid_live_v5b.json"
WATCHDOG_V2 = HERE / "h22_S_loss_grid_watchdog_v2.py"
MEMORY_MONITOR = HERE / "g4_memory_monitor_v1.py"
CRASH_LABEL = "h22a_full_loss_blind_T80_Dp0_Qn41_Rp350_M1_A800"
CRASH_WORKER_RESULT = NEW / f"models/{CRASH_LABEL}/worker_result.json"
CRASH_WATCHDOG_PARTIAL = NEW / f"control/{CRASH_LABEL}/watchdog_partial.json"
CRASH_QUEUE_DIR = NEW.parent / f"queue_control_v3/h22_S_v2c_loss_holdouts_1797048057068_{CRASH_LABEL}"
CRASH_QUEUE_LOG = CRASH_QUEUE_DIR / f"{CRASH_LABEL}.log"
CRASH_QUEUE_ATTEMPT = CRASH_QUEUE_DIR / f"{CRASH_LABEL}_attempt.json"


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
    orig = read(ORIG_PLAN)
    locked = read(LOCK)
    assert locked["manifest"] == source(ORIG_PLAN)
    assert locked["ready_for_independent_native_points"] and not locked["blind_outcomes_opened"]
    assert not RESULT.exists(), RESULT
    check_sources(orig["source_manifest"])
    check_sources(locked["training_receipts"])

    # Verify the exact preserved #7 watchdog crash evidence before creating v5b.
    crash_log_text = CRASH_QUEUE_LOG.read_text(encoding="utf-8-sig")
    assert "'int' and 'NoneType'" in crash_log_text and "PrivateMemorySize64" in crash_log_text
    assert read(CRASH_WORKER_RESULT)["status"] == "COMPLETE_SIGNED500_FINITE_LOSS_CASE"
    assert read(CRASH_QUEUE_ATTEMPT)["receipt_status"] == "INCOMPLETE_PRIOR_ATTEMPT"
    assert CRASH_WATCHDOG_PARTIAL.is_file()

    from h22_S_loss_precision_runner_v1 import audit_completed_job
    wd_v2_src = source(WATCHDOG_V2)

    jobs = []
    reused_training = []
    reused_blind = []
    resumed_blind = []
    pending_blind = []
    preserved_crash = []

    for j in orig["jobs"]:
        label = j["label"]
        if j["phase"] != "blind":
            assert previous_attempt(j)[0] == "COMPLETED"
            packet = AUDITS / f"{label}.json"
            assert packet.is_file() and read(packet)["job"] == j["params"]
            reused_training.append(label)
            jobs.append(dict(j))
            continue

        state, _ = previous_attempt(j)
        if state == "COMPLETED":
            packet = AUDITS / f"{label}.json"
            assert packet.is_file() and read(packet)["job"] == j["params"]
            assert audit_completed_job(j)["passed"]
            reused_blind.append(label)
            jobs.append(dict(j))
        elif state == "PENDING":
            new_job = dict(j, watchdog=wd_v2_src)
            assert previous_attempt(new_job)[0] == "PENDING"
            pending_blind.append(label)
            jobs.append(new_job)
        elif state == "INCOMPLETE_PRIOR_ATTEMPT":
            assert label == CRASH_LABEL, label
            old_params = read(j["params"]["path"])
            new_label = f"{label}_r2"
            target = NEW / "model_jobs" / f"{new_label}.json"
            write_new(target, dict(
                old_params,
                label=new_label,
                purpose="H22_signed_loss_blind",
                prior_watchdog_crash_label=label,
                prior_watchdog_crash_reason="PrivateMemorySize64_None_TypeError_during_CLOSE_DESKTOP",
            ))
            new_job = dict(
                j,
                label=new_label,
                group=new_label,
                params=source(target),
                watchdog=wd_v2_src,
                native_result=str(NEW / "models" / new_label / "worker_result.json"),
                watchdog_result=str(NEW / "control" / new_label / "watchdog_result.json"),
            )
            assert previous_attempt(new_job)[0] == "PENDING"
            resumed_blind.append(new_label)
            preserved_crash.append(dict(
                crashed_label=label,
                resumed_label=new_label,
                worker_result=source(CRASH_WORKER_RESULT),
                watchdog_partial=source(CRASH_WATCHDOG_PARTIAL),
                queue_log=source(CRASH_QUEUE_LOG),
                queue_attempt=source(CRASH_QUEUE_ATTEMPT),
                stop_reason="WATCHDOG_V1_PRIVATEMEMORYSIZE64_NONE_TYPEERROR_ON_CLOSE_DESKTOP",
            ))
            jobs.append(new_job)
        else:
            raise AssertionError((label, state))

    assert len(jobs) == 60
    assert len(reused_training) == 52 and len(reused_blind) == 6
    assert len(resumed_blind) == 1 and len(pending_blind) == 1
    blind_keys = set()
    for j in jobs:
        if j["phase"] == "blind":
            p = read(j["params"]["path"])
            blind_keys.add(slot_key(dict(p["points"][0], temperature_C=j["temperature_C"])))
    assert blind_keys == set(HOLDOUT)

    sources = _dedup_sources(
        orig["source_manifest"]
        + [source(x) for x in (
            ORIG_PLAN, LOCK, Path(__file__), WATCHDOG_V2, MEMORY_MONITOR,
            CRASH_WORKER_RESULT, CRASH_WATCHDOG_PARTIAL, CRASH_QUEUE_LOG, CRASH_QUEUE_ATTEMPT,
        )]
    )
    write_new(PLAN, dict(
        orig,
        utc=utc(),
        jobs=jobs,
        groups={j["group"]: 1 for j in jobs},
        source_manifest=sources,
        parent_v5_manifest=source(ORIG_PLAN),
        locked_pre_holdout_model=source(LOCK),
        same_60_coordinates=True,
        original_failed_raw_preserved=True,
        original_5pct_field_gate_unchanged=True,
        reused_completed_native_runs=58,
        reused_completed_blind_labels=reused_blind,
        resumed_blind_labels=resumed_blind,
        remaining_pending_blind_labels=pending_blind,
        preserved_v5_watchdog_crash_attempts=preserved_crash,
        G4_pass=False,
    ))
    guard()
    print(
        "H22_LOSS_HOLDOUTS_V5B_PREFLIGHT",
        f"reused_blind={len(reused_blind)}",
        f"resumed={resumed_blind}",
        f"pending={pending_blind}",
        PLAN,
        flush=True,
    )


def run_native_blind(plan, tag):
    from h22_S_loss_precision_runner_v1 import audit_completed_job, run as native_run
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    baseline = live_resources()
    for job in plan["jobs"]:
        if job["phase"] != "blind":
            continue
        label = job["label"]
        packet = AUDITS / f"{label}.json"
        if packet.is_file():
            assert read(packet)["job"] == job["params"] and previous_attempt(job)[0] == "COMPLETED"
            continue
        progress = dict(
            utc=utc(), phase="blind_v5b",
            completed_native_cases=len(list(AUDITS.glob("*.json"))),
            total_native_cases=60, active_label=label,
        )
        atomic_snapshot(PROGRESS, dict(progress, status="running"))
        try:
            state = previous_attempt(job)[0]
            if state == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                native_run(PLAN, tag + "_" + label, [job["group"]], workers=1, max_new=1)
            assert previous_attempt(job)[0] == "COMPLETED"
            case = audit_completed_job(job)
            saved = check_saved_decimal(job)
            assert case["passed"] and case["loss"]["native_axis_value_hashes_exact"]
            write_new(packet, dict(
                job=job["params"], case=case["loss"], mesh=job["mesh_level"],
                configuration=saved, phase="blind",
            ))
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(
                progress, status="stopped_with_evidence_preserved",
                blocked_at=label, error=repr(err),
            ))
            raise


def collected_blind(plan):
    result = []
    for job in (j for j in plan["jobs"] if j["phase"] == "blind"):
        file = AUDITS / f"{job['label']}.json"
        receipt = read(file)
        assert receipt["job"] == job["params"] and receipt["phase"] == "blind" and receipt["mesh"] == job["mesh_level"]
        c, native = receipt["case"], receipt["configuration"]
        check_sources([c[k] for k in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        check_sources([native["project"]] + [r["source"] for r in native["profiles"]])
        result.append(dict(receipt=source(file), **receipt))
    return result


def score(plan):
    locked = read(LOCK)
    assert locked["ready_for_independent_native_points"] and not locked["blind_outcomes_opened"]
    assert locked["manifest"] == source(ORIG_PLAN) and locked["field_values_hash"] == canonical_hash(locked["loss_W"])
    check_sources(locked["training_receipts"])
    raw = collected_blind(plan)
    assert len(raw) == 8 and {slot_key(entry["case"]) for entry in raw} == set(HOLDOUT)
    law = native_map(locked, plan["compiled_signed_loss_evaluator"])
    residuals = []
    try:
        for case in raw:
            row = case["case"]
            k = slot_key(row)
            expected = np.array([row["samples"][f]["mean"] for f in COMPONENTS])
            predicted = law.evaluate(*k[:3], k[3] * math.pi / 30)[:3]
            relative = np.abs(predicted - expected) / np.maximum(expected, 1e-4)
            residuals.append(dict(
                coordinates=k, observed_W=expected.tolist(), predicted_W=predicted.tolist(),
                relative_error=relative.tolist(), passed=bool(np.max(relative) <= 0.05),
            ))
    finally:
        law.close()
    good = all(c["passed"] for c in residuals)
    write_new(RESULT, dict(
        utc=utc(),
        model=source(LOCK),
        continuation_manifest=source(PLAN),
        preserved_v5_watchdog_crash_attempts=plan["preserved_v5_watchdog_crash_attempts"],
        independent_native_receipts=[c["receipt"] for c in raw],
        per_component_relative_limit=0.05,
        independent_checks=residuals,
        conditional_dynamic_loss_accepted=good,
        model_scope="Original H22 task: T 20–120 C, Id ±2 A, Iq ±82 A, speed ±500 rpm",
        real_thermal_validated=False,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(), phase="blind_v5b", completed_native_cases=60, total_native_cases=60,
        status="independent_loss_passed" if good else "independent_loss_failed",
        result=source(RESULT),
    ))
    guard()
    print("H22_SIGNED_LOSS_8_INDEPENDENT_NATIVE_V5B", good, RESULT, flush=True)
    if not good:
        raise SystemExit("Independent loss prediction comparison failed")


def run(tag):
    guard()
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    anchor = read(ANCHOR_RESULT)
    assert anchor["manifest"] == source(ANCHORS) and anchor["physical_witness_pass"]
    locked = read(LOCK)
    assert locked["manifest"] == source(ORIG_PLAN) and locked["ready_for_independent_native_points"]
    AUDITS.mkdir(exist_ok=True)
    run_native_blind(plan, tag)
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
