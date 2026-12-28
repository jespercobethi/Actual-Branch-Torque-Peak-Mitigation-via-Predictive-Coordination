"""Route A (V6d Diag-1): 8-case non-zero-q 1D targeted curvature diagnostic slice (M1_A800, ~1 hour).

Strictly additive and leakage-free continuation after V6c-Gold independent blind validation
failed PM_eddy_W (+14.25% to +14.60% > 5.0% at (80, 0, +-31, +-125)):
- Preserves all v1..v6c and pilot1a manifests, receipts, models, failed attempts, and original 5% gates untouched.
- Uses official ANSYS ArnoldMagnetics N38AH 60C/80C/100C materials.
- Evaluates 8 decoupled 1D diagnostic points on Id=-2 A to pinpoint minimal V6d densification & kernel v3:
    1) (60, -2, 10, 200): tests [0, 20] midpoint curvature at T=60C (checks if Iq=+-10 is needed).
    2) (60, -2, 30, 200): measures [20, 41] saturation knee at T=60C, rpm=+200 (reusable if V6d adds Iq=+-30).
    3) (60, -2, 51, 200): tests [41, 61] post-knee midpoint at T=60C (checks if Iq=+-51 is needed).
    4) (60, -2, 30,  50): completes {50, 200, 500} rpm fiber at (60, -2, 30) (reusable if V6d adds Iq=+-30).
    5) (60, -2, 30, 500): completes {50, 200, 500} rpm fiber at (60, -2, 30) (reusable if V6d adds Iq=+-30).
    6) (60, -2, 30, 125): pure rpm=125 log-log PCHIP check on exact (60, -2, 30) fiber (zero T/Id/Iq error).
    7) (100, -2, 30, 200): measures [20, 41] knee at T=100C, rpm=+200 (reusable if V6d adds Iq=+-30).
    8) (80, -2, 41, 200): pure T=80C check at exact grid (Id=-2, Iq=41, rpm=+200) to settle lin-T vs T-PCHIP vs T=80 plane.
- All 8 coordinates are permanently recorded and excluded from any future V6d blind holdout set.
"""
import argparse
import itertools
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


PLAN = NEW / "S_release/h22_S_loss_v6d_diag1_manifest_v1.json"
RESULT = NEW / "S_release/h22_S_loss_v6d_diag1_result_v1.json"
PROGRESS = NEW / "logs/S_loss_v6d_diag1_live_v1.json"
AUDITS = NEW / "S_release/loss_v6d_diag1_readback_v1"
V6C_RESULT = NEW / "S_release/h22_S_loss_grid_validation_v6c.json"
V6C_LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v6c.json"
V5_RESULT = NEW / "S_release/h22_S_loss_grid_validation_v5.json"
PILOT1A_RESULT = NEW / "S_release/h22_S_loss_pilot1a_result_v1.json"
WATCHDOG_V3 = HERE / "h22_S_loss_grid_watchdog_v3.py"
WORKER_V2 = HERE / "h22_S_loss_grid_worker_v2.py"
MEMORY_MONITOR = HERE / "g4_memory_monitor_v1.py"
MAT_DIR = Path(r"E:\B_G2_em_20261113_v1\materials")

# 8 targeted 1D curvature diagnostic cases (all M1_A800, Id=-2 A, strictly non-zero Iq)
DIAG1_SPECS = (
    ("Iq_slice_T60",   60, -2, 10, 200),
    ("Iq_slice_T60",   60, -2, 30, 200),
    ("Iq_slice_T60",   60, -2, 51, 200),
    ("Iq30_rpm_T60",   60, -2, 30,  50),
    ("Iq30_rpm_T60",   60, -2, 30, 500),
    ("Iq30_rpm_check", 60, -2, 30, 125),
    ("Iq30_T100",     100, -2, 30, 200),
    ("T80_knee_check", 80, -2, 41, 200),
)


def fmt_signed(prefix, val):
    return f"{prefix}{'p' if val >= 0 else 'n'}{abs(val)}"


def case_label(T, Id, Iq, rpm):
    return f"h22a_v6ddiag1_T{T}_{fmt_signed('D', Id)}_{fmt_signed('Q', Iq)}_{fmt_signed('R', rpm)}_M1_A800"


def prepare():
    guard()
    assert not PLAN.exists(), PLAN
    assert not RESULT.exists(), RESULT
    v6c_res = read(V6C_RESULT)
    v6c_lock = read(V6C_LOCK)
    v5_res = read(V5_RESULT)
    p1a_res = read(PILOT1A_RESULT)
    assert not v6c_res["conditional_dynamic_loss_accepted"]

    # Verify strict disjointness from all existing grid, pilot1a, v5 blind, and v6c blind coordinates
    v6c_grid_coords = set(itertools.product(*v6c_lock["axes"]))
    v6c_blind_coords = {tuple(chk["coordinates"]) for chk in v6c_res["independent_checks"]}
    v5_blind_coords = {tuple(chk["coordinates"]) for chk in v5_res["independent_checks"]}
    p1a_coords = {
        (r["temperature_C"], r["id_A"], r["iq_A"], r["rpm"])
        for r in p1a_res["records"]
    }
    forbidden = v6c_grid_coords | v6c_blind_coords | v5_blind_coords | p1a_coords

    mat_sources = [source(MAT_DIR / f"N38AH_{T}C.json") for T in (20, 60, 80, 100, 120)]
    wd_src = source(WATCHDOG_V3)

    jobs = []
    seen_coords = set()
    for slc, T, Id, Iq, rpm in DIAG1_SPECS:
        coord = (T, Id, Iq, rpm)
        assert coord not in seen_coords, coord
        assert coord not in forbidden, ("Coordinate already exists in historical grid/blind/pilot", coord)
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
            purpose=f"H22_routeA_v6d_diag1_{slc}",
        ))
        job = dict(
            label=label,
            group=label,
            phase="v6d_diag1",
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
        source(V6C_RESULT),
        source(V6C_LOCK),
        source(V5_RESULT),
        source(PILOT1A_RESULT),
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
        purpose="Route A (V6d Diag-1) 8-case 1D targeted curvature diagnostic slice (Iq/rpm/T slices, M1_A800)",
        diagnostic_coordinates=[list(c[1:]) for c in DIAG1_SPECS],
        jobs=jobs,
        groups={j["group"]: 1 for j in jobs},
        source_manifest=sources,
        independently_reused_sources=[],
        diagnostic_1d_pilot_only=True,
        excluded_from_future_v6d_blind_holdout=True,
        original_5pct_field_gate_unchanged=True,
        G4_pass=False,
    ))
    guard()
    print(f"H22_V6D_DIAG1_PREFLIGHT ready={len(jobs)} {PLAN}", flush=True)


def run_diag(tag):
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
            phase="v6d_diag1",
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
                phase="v6d_diag1",
            ))
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(
                progress,
                status="stopped_with_evidence_preserved",
                blocked_at=label,
                error=repr(err),
            ))
            raise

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
        excluded_from_future_v6d_blind_holdout=True,
        records=records,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(),
        phase="v6d_diag1",
        status="complete" if all_pass else "completed_with_failures",
        completed_cases=len(records),
        total_cases=total,
        result=source(RESULT),
    ))
    guard()
    print("H22_V6D_DIAG1_COMPLETE", all_pass, len(records), RESULT, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    args = ap.parse_args()
    if args.prepare:
        prepare()
    else:
        run_diag(args.tag)
