"""Option 1A: 9-case non-zero-q 1D curvature diagnostic pilot (M1_A800, ~1 hour).

Strictly additive and leakage-free:
- Preserves all v1..v5b manifests, receipts, and 5% field-balance gates untouched.
- Uses official ANSYS ArnoldMagnetics N38AH 60C/80C/100C/120C materials.
- Evaluates 3 1D slices (3 T points, 3 Iq points, 3 rpm points) on Id=-2 A to
  measure exact PM_eddy_W, stator_core_W, and rotor_core_W curvature before
  locking the minimal v6 grid and additive v2 loss kernel.
- All 9 pilot coordinates are permanently excluded from any future v6 blind set.
"""
import argparse
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from g34_common import guard, read, utc
from h22_fullsuite_new_location_v1 import NEW
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_precision_runner_v2 import (
    atomic_snapshot, audit_completed_job, available_to_start, check_sources,
    live_resources, previous_attempt, run as native_run, source, write_new,
)


PLAN = NEW / "S_release/h22_S_loss_pilot1a_manifest_v1.json"
RESULT = NEW / "S_release/h22_S_loss_pilot1a_result_v1.json"
PROGRESS = NEW / "logs/S_loss_pilot1a_live_v1.json"
AUDITS = NEW / "S_release/loss_pilot1a_readback_v1"
V5_RESULT = NEW / "S_release/h22_S_loss_grid_validation_v5.json"
V5_LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v5.json"
WATCHDOG_V3 = HERE / "h22_S_loss_grid_watchdog_v3.py"
WORKER_V2 = HERE / "h22_S_loss_grid_worker_v2.py"
MEMORY_MONITOR = HERE / "g4_memory_monitor_v1.py"
MAT_DIR = Path(r"E:\B_G2_em_20261113_v1\materials")

# 9 diagnostic 1D slice cases (all M1_A800, Id=-2 A, strictly non-zero Iq)
PILOT_SPECS = (
    # T-slice at (Id=-2, Iq=+82, rpm=+200) — complements existing T=20 and T=120
    ("T_slice", 60,  -2, 82, 200),
    ("T_slice", 80,  -2, 82, 200),
    ("T_slice", 100, -2, 82, 200),
    # Iq-slice at (T=120, Id=-2, rpm=+200) — complements existing Iq=0 and Iq=+82
    ("Iq_slice", 120, -2, 20, 200),
    ("Iq_slice", 120, -2, 41, 200),
    ("Iq_slice", 120, -2, 61, 200),
    # rpm-slice at (T=120, Id=-2, Iq=+82) — complements existing rpm=+200 and +500
    ("rpm_slice", 120, -2, 82, 50),
    ("rpm_slice", 120, -2, 82, 100),
    ("rpm_slice", 120, -2, 82, 350),
)


def fmt_signed(prefix, val):
    return f"{prefix}{'p' if val >= 0 else 'n'}{abs(val)}"


def case_label(T, Id, Iq, rpm):
    return f"h22a_pilot1a_T{T}_{fmt_signed('D', Id)}_{fmt_signed('Q', Iq)}_{fmt_signed('R', rpm)}_M1_A800"


def prepare():
    guard()
    assert not PLAN.exists(), PLAN
    assert not RESULT.exists(), RESULT
    v5 = read(V5_RESULT)
    assert not v5["conditional_dynamic_loss_accepted"]

    mat_sources = [source(MAT_DIR / f"N38AH_{T}C.json") for T in (20, 60, 80, 100, 120)]
    wd_src = source(WATCHDOG_V3)

    jobs = []
    seen_coords = set()
    for slc, T, Id, Iq, rpm in PILOT_SPECS:
        coord = (T, Id, Iq, rpm)
        assert coord not in seen_coords, coord
        seen_coords.add(coord)
        label = case_label(T, Id, Iq, rpm)
        stop = 0.08 * 500.0 / abs(rpm)
        dt = stop / 800.0
        assert round(stop / dt) == 800
        params_path = NEW / "model_jobs" / f"{label}.json"
        write_new(params_path, dict(
            label=label,
            tilt_deg=20,
            temperature_C=T,
            steel_mm=5,
            gap_mm=0.5,
            points=[dict(id_A=Id, iq_A=Iq, rpm=rpm)],
            dt_s=dt,
            native_cores=1,
            purpose=f"H22_option1a_1d_diagnostic_{slc}",
        ))
        job = dict(
            label=label,
            group=label,
            phase="pilot1a",
            diagnostic_slice=slc,
            tilt_deg=20,
            temperature_C=T,
            kind="loss",
            points=1,
            mesh_level=1,
            params=source(params_path),
            watchdog=wd_src,
            native_result=str(NEW / "models" / label / "worker_result.json"),
            watchdog_result=str(NEW / "control" / label / "watchdog_result.json"),
        )
        assert previous_attempt(job)[0] == "PENDING", label
        jobs.append(job)

    sources = [
        source(V5_RESULT),
        source(V5_LOCK),
        source(Path(__file__)),
        wd_src,
        source(WORKER_V2),
        source(MEMORY_MONITOR),
        source(HERE / "h22_S_loss_precision_raw_v2.py"),
        source(HERE / "h22_S_loss_precision_interval_v2.py"),
        source(HERE / "h22_S_loss_precision_runner_v2.py"),
        *mat_sources,
    ]
    write_new(PLAN, dict(
        schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3",
        utc=utc(),
        purpose="Option 1A 9-case 1D curvature diagnostic pilot (T/Iq/rpm slices, M1_A800)",
        jobs=jobs,
        groups={j["group"]: 1 for j in jobs},
        source_manifest=sources,
        independently_reused_sources=[],
        diagnostic_1d_pilot_only=True,
        excluded_from_future_v6_blind_holdout=True,
        original_5pct_field_gate_unchanged=True,
        G4_pass=False,
    ))
    guard()
    print(f"H22_PILOT1A_PREFLIGHT ready={len(jobs)} {PLAN}", flush=True)


def run_pilot(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    AUDITS.mkdir(parents=True, exist_ok=True)
    baseline = live_resources()
    total = len(plan["jobs"])

    for job in plan["jobs"]:
        label = job["label"]
        packet = AUDITS / f"{label}.json"
        if packet.is_file():
            assert read(packet)["job"] == job["params"] and previous_attempt(job)[0] == "COMPLETED"
            continue
        progress = dict(
            utc=utc(),
            phase="pilot1a",
            completed_cases=len(list(AUDITS.glob("*.json"))),
            total_cases=total,
            active_label=label,
            active_slice=job["diagnostic_slice"],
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
            assert case["passed"] and case["loss"]["native_axis_value_hashes_exact"], (label, case["loss"]["gates"])
            write_new(packet, dict(
                job=job["params"],
                case=case["loss"],
                mesh=job["mesh_level"],
                diagnostic_slice=job["diagnostic_slice"],
                configuration=saved,
                phase="pilot1a",
            ))
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(
                progress,
                status="stopped_with_evidence_preserved",
                blocked_at=label,
                error=repr(err),
            ))
            raise

    # All 9 completed & passed single-case 5% gates — summarize cleanly
    records = []
    for job in plan["jobs"]:
        packet = AUDITS / f"{job['label']}.json"
        rec = read(packet)
        c = rec["case"]
        s = c["samples"]
        records.append(dict(
            label=job["label"],
            diagnostic_slice=job["diagnostic_slice"],
            temperature_C=c["temperature_C"],
            id_A=c["id_A"],
            iq_A=c["iq_A"],
            rpm=c["rpm"],
            field_balance_relative=c["field_balance_relative"],
            passed=c["finite_case_numeric_pass"] and c["H_snapshot_bound"]["coverage_pass"],
            PM_eddy_W=s["PM_eddy_W"]["mean"],
            stator_core_W=s["stator_core_W"]["mean"],
            rotor_core_W=s["rotor_core_W"]["mean"],
            torque_Nm=s["native_moving_torque_Nm"]["mean"],
            receipt=source(packet),
        ))
    all_pass = len(records) == total and all(r["passed"] for r in records)
    write_new(RESULT, dict(
        utc=utc(),
        manifest=source(PLAN),
        completed_cases=len(records),
        planned_cases=total,
        all_pilot_cases_pass_5pct_gates=all_pass,
        excluded_from_future_v6_blind_holdout=True,
        records=records,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(),
        phase="pilot1a",
        status="complete" if all_pass else "completed_with_failures",
        completed_cases=len(records),
        total_cases=total,
        result=source(RESULT),
    ))
    guard()
    print("H22_PILOT1A_COMPLETE", all_pass, len(records), RESULT, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    args = ap.parse_args()
    if args.prepare:
        prepare()
    else:
        run_pilot(args.tag)
