"""V6c-Gold signed loss grid (4T x 2Id x 9Iq x 6rpm = 432 nodes) + fresh 8-point unopened blind holdout.

Strictly additive and leakage-free continuation from V6b-Gold after FlexNet -97,121 interrupted
the 72nd node (h22a_v6b_grid_T60_Dn2_Qp0_Rn200_M3_B7200_A3200_zero_q) while ansyslmd was down:
- Preserves all v1..v6b and pilot1a manifests, receipts, models, failed attempts, and original 5% gates untouched.
- Reuses 71 already-verified on-grid native runs:
    * 48 v5 grid + 6 on-grid pilot1a + 16 passed v6 +-50 rpm zero-q
    * 1 passed v6b (60, -2, 0, -500) M5_B14400_A3200 node (field_balance = 1.4214% <= 5.0%, 6/6 gates pass)
  plus 4 v5 refinements.
- Completes the remaining 361 grid nodes under unchanged 5.0% gates:
    * 8 +-200 rpm zero-q at T=60/100: M3_B7200_A3200 -> M5_B7200_A3200 -> M5_B14400_A3200
    * 7 remaining +-500 rpm zero-q at T=60/100: M5_B14400_A3200
    * 346 non-zero-q M1_A800 nodes
- Seals pre-holdout model lock (h22_S_loss_grid_before_holdout_v6c.json) using contact_port_v2
  (g4_signed_loss_kernel_v2.h) BEFORE running any of the 8 brand-new unopened blind holdouts.
- Evaluates the 8 unopened blind holdouts under the unchanged 5.0% per-component relative limit.
"""
import argparse
import itertools
import math
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
D34 = HERE.parent
sys.path[:0] = [str(HERE), str(D34 / "g4_cpp"), str(D34)]

from g34_common import guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_fit_native_coenergy_v3 import canonical_hash
from h22_contact_loss_port_v2 import LAW_V2, PROOF as CPP_PROOF
from h22_fullsuite_new_location_v1 import NEW
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_dynamic_loss_experiment_v5 import (
    LOCK as V5_LOCK, RESULT as V5_RESULT, slot_key,
)
from h22_S_dynamic_loss_experiment_v6 import (
    AUDITS as V6_AUDITS, PLAN as V6_PLAN,
)
from h22_S_dynamic_loss_experiment_v6b import (
    AUDITS as V6B_AUDITS, PLAN as V6B_PLAN,
)
from h22_S_loss_pilot1a_v1 import RESULT as PILOT1A_RESULT
from h22_S_loss_precision_runner_v2 import (
    atomic_snapshot, audit_completed_job, available_to_start, check_sources,
    live_resources, previous_attempt, run as native_run, source, write_new,
)


PLAN = NEW / "S_release/h22_S_loss_grid_manifest_v6c.json"
LOCK = NEW / "S_release/h22_S_loss_grid_before_holdout_v6c.json"
RESULT = NEW / "S_release/h22_S_loss_grid_validation_v6c.json"
PROGRESS = NEW / "logs/S_loss_grid_live_v6c.json"
AUDITS = NEW / "S_release/loss_grid_readback_v6c"

GRID = (
    (20, 60, 100, 120),
    (-2, 2),
    (-82, -61, -41, -20, 0, 20, 41, 61, 82),
    (-500, -200, -50, 50, 200, 500),
)
# Brand-new strictly unopened 8-point blind holdout (disjoint from v5 grid, v5 blind, pilot1a, v6/v6b/v6c grid)
HOLDOUT = (
    (80, 0, -31, -125),
    (80, 0,  31, -125),
    (80, 0, -31,  125),
    (80, 0,  31,  125),
    (80, 0, -71, -350),
    (80, 0,  71, -350),
    (80, 0, -71,  350),
    (80, 0,  71,  350),
)
REFINE = ((20, -2, -82, -500), (120, 2, 82, 500))
COMPONENTS = ("PM_eddy_W", "stator_core_W", "rotor_core_W")
REGULARIZATION_RAD_S = 2.5
PER_COMPONENT_LIMIT = 0.05

WATCHDOG_GRID = HERE / "h22_S_loss_grid_watchdog_v3.py"
WORKER_GRID = HERE / "h22_S_loss_grid_worker_v2.py"
WATCHDOG_B7200 = HERE / "h22_S_loss_precision_band7200_watchdog_v3.py"
WORKER_B7200 = HERE / "h22_S_loss_precision_band7200_worker_v3.py"
BUILDER_B7200 = HERE / "g4_sector_motion_builder_band7200_v2.py"
WATCHDOG_B14400 = HERE / "h22_S_loss_precision_band14400_watchdog_v1.py"
WORKER_B14400 = HERE / "h22_S_loss_precision_band14400_worker_v1.py"
BUILDER_B14400 = HERE / "g4_sector_motion_builder_band14400_v1.py"
MEMORY_MONITOR = HERE / "g4_memory_monitor_v1.py"
MAT_DIR = Path(r"E:\B_G2_em_20261113_v1\materials")

PRIOR_V6B_FLEXNET_FAIL_LABEL = "h22a_v6b_grid_T60_Dn2_Qp0_Rn200_M3_B7200_A3200_zero_q"


def fmt_signed(prefix, val):
    return f"{prefix}{'p' if val >= 0 else 'n'}{abs(val)}"


def coord_slug(T, Id, Iq, rpm):
    return f"T{T}_{fmt_signed('D', Id)}_{fmt_signed('Q', Iq)}_{fmt_signed('R', rpm)}"


def make_job(label, phase, T, Id, Iq, rpm, mesh_level, steel_mm, gap_mm, steps, watchdog_src, purpose, band_sides=None):
    stop = 0.08 * 500.0 / abs(rpm)
    dt = stop / float(steps)
    assert round(stop / dt) == steps
    params_path = NEW / "model_jobs" / f"{label}.json"
    payload = dict(
        label=label,
        tilt_deg=20,
        temperature_C=T,
        steel_mm=steel_mm,
        gap_mm=gap_mm,
        points=[dict(id_A=Id, iq_A=Iq, rpm=rpm)],
        dt_s=dt,
        native_cores=1,
        purpose=purpose,
    )
    if band_sides is not None:
        payload["band_sides"] = band_sides
    write_new(params_path, payload)
    job = dict(
        label=label,
        group=label,
        phase=phase,
        tilt_deg=20,
        temperature_C=T,
        kind="loss",
        points=1,
        mesh_level=mesh_level,
        params=source(params_path),
        watchdog=watchdog_src,
        native_result=str(NEW / "models" / label / "worker_result.json"),
        watchdog_result=str(NEW / "control" / label / "watchdog_result.json"),
    )
    assert previous_attempt(job)[0] == "PENDING", label
    return job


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
    assert not PLAN.exists(), PLAN
    assert not LOCK.exists(), LOCK
    assert not RESULT.exists(), RESULT

    v5_lock, v5_res, p1a_res, v6_plan, v6b_plan, cpp_proof = map(
        read, (V5_LOCK, V5_RESULT, PILOT1A_RESULT, V6_PLAN, V6B_PLAN, CPP_PROOF),
    )
    assert not v5_res["conditional_dynamic_loss_accepted"]
    assert p1a_res["all_pilot_cases_pass_5pct_gates"] and p1a_res["completed_cases"] == 9
    assert cpp_proof["all_software_checks_pass"] and cpp_proof["loss_kernel_law"] == LAW_V2
    dll_src = cpp_proof["dll"]
    check_sources([dll_src])

    grid_keys = list(itertools.product(*GRID))
    grid_set = set(grid_keys)
    holdout_set = set(HOLDOUT)
    assert len(grid_keys) == 432 and len(holdout_set) == 8
    assert grid_set.isdisjoint(holdout_set)

    # Strict zero-leakage: HOLDOUT disjoint from v5 blind & pilot1a, and all v6/v6b blind jobs still PENDING.
    v5_blind_coords = {tuple(chk["coordinates"]) for chk in v5_res["independent_checks"]}
    p1a_coords = {
        (r["temperature_C"], r["id_A"], r["iq_A"], r["rpm"])
        for r in p1a_res["records"]
    }
    assert holdout_set.isdisjoint(v5_blind_coords)
    assert holdout_set.isdisjoint(p1a_coords)
    assert all(previous_attempt(j)[0] == "PENDING" for j in v6_plan["blind_jobs"])
    assert all(previous_attempt(j)[0] == "PENDING" for j in v6b_plan["blind_jobs"])

    # Verify the preserved failed v6b FlexNet -97,121 attempt remains untouched on disk
    prior_flex_job = next(j for j in v6b_plan["jobs"] if j["label"] == PRIOR_V6B_FLEXNET_FAIL_LABEL)
    assert previous_attempt(prior_flex_job)[0] == "FAILED_PRIOR_WATCHDOG", PRIOR_V6B_FLEXNET_FAIL_LABEL

    # Collect reusable verified training receipts:
    #   48 v5 grid + 6 pilot1a + 16 v6 +-50 rpm zero-q + 1 v6b B14400 zero-q = 71 nodes, plus 4 v5 refinements.
    reused_grid = {}
    reused_refine = []
    for ref in v5_lock["training_receipts"]:
        check_sources([ref])
        rec = read(ref["path"])
        c = rec["case"]
        assert c["finite_case_numeric_pass"] and c["H_snapshot_bound"]["coverage_pass"]
        k = slot_key(c)
        if rec["phase"] == "grid":
            assert k in grid_set and k not in reused_grid
            reused_grid[k] = dict(origin="v5_grid", coordinate=list(k), receipt=ref, mesh=rec["mesh"])
        elif rec["phase"] == "refine":
            reused_refine.append(dict(origin="v5_refine", coordinate=list(k), receipt=ref, mesh=rec["mesh"]))
        else:
            raise AssertionError(rec["phase"])
    assert len(reused_grid) == 48 and len(reused_refine) == 4

    for r in p1a_res["records"]:
        k = (r["temperature_C"], r["id_A"], r["iq_A"], r["rpm"])
        if k in grid_set:
            assert k not in reused_grid
            check_sources([r["receipt"]])
            rec = read(r["receipt"]["path"])
            assert rec["case"]["finite_case_numeric_pass"] and rec["case"]["H_snapshot_bound"]["coverage_pass"]
            reused_grid[k] = dict(origin="pilot1a", coordinate=list(k), receipt=r["receipt"], mesh=rec["mesh"])
    assert len(reused_grid) == 54

    for item in v6_plan["zero_q_50_ladders"]:
        fpath = V6_AUDITS / f"zero_q_{item['slug']}.json"
        ref = source(fpath)
        rec = read(fpath)
        assert rec["passed"] and rec["phase"] == "grid"
        c = rec["case"]
        assert c["finite_case_numeric_pass"] and c["H_snapshot_bound"]["coverage_pass"]
        check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        k = slot_key(c)
        assert k == tuple(item["coordinate"]) and k in grid_set and k not in reused_grid
        reused_grid[k] = dict(origin="v6_zero_q_50", coordinate=list(k), receipt=ref, mesh=rec["mesh"])
    assert len(reused_grid) == 70

    for item in v6b_plan["zero_q_hi_ladders"]:
        fpath = V6B_AUDITS / f"zero_q_{item['slug']}.json"
        if not fpath.is_file():
            continue
        ref = source(fpath)
        rec = read(fpath)
        assert rec["passed"] and rec["phase"] == "grid"
        c = rec["case"]
        assert c["finite_case_numeric_pass"] and c["H_snapshot_bound"]["coverage_pass"]
        check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        k = slot_key(c)
        assert k == tuple(item["coordinate"]) and k in grid_set and k not in reused_grid
        reused_grid[k] = dict(origin="v6b_zero_q_hi", coordinate=list(k), receipt=ref, mesh=rec["mesh"])
    assert len(reused_grid) == 71 and (60, -2, 0, -500) in reused_grid

    wd_grid_src = source(WATCHDOG_GRID)
    wd_b7200_src = source(WATCHDOG_B7200)
    wd_b14400_src = source(WATCHDOG_B14400)

    # Build remaining jobs:
    #   1) 15 remaining zero-q +-200/+-500 rpm adaptive ladders:
    #        * +-200 rpm (8 coords): M3_B7200_A3200 -> M5_B7200_A3200 -> M5_B14400_A3200
    #        * +-500 rpm (7 coords): M5_B14400_A3200
    #   2) 346 non-zero-q M1_A800 grid jobs
    #   3) 8 brand-new unopened blind M1_A800 holdout jobs
    zero_q_hi_ladders = []
    nonzero_grid_jobs = []
    all_jobs = []

    missing_grid = [k for k in grid_keys if k not in reused_grid]
    assert len(missing_grid) == 361

    for k in missing_grid:
        T, Id, Iq, rpm = k
        slug = coord_slug(T, Id, Iq, rpm)
        if Iq == 0:
            attempts = []
            if abs(rpm) == 200:
                attempts.append(make_job(
                    f"h22a_v6c_grid_{slug}_M3_B7200_A3200_zero_q", "grid_zero_q", T, Id, Iq, rpm,
                    3, 2.0, 0.20, 3200, wd_b7200_src, "V6c-Gold zero-q 200rpm attempt 1 (M3_B7200_A3200)",
                    band_sides=7200,
                ))
                attempts.append(make_job(
                    f"h22a_v6c_grid_{slug}_M5_B7200_A3200_zero_q", "grid_zero_q", T, Id, Iq, rpm,
                    5, 1.25, 0.10, 3200, wd_b7200_src, "V6c-Gold zero-q 200rpm attempt 2 (M5_B7200_A3200)",
                    band_sides=7200,
                ))
                attempts.append(make_job(
                    f"h22a_v6c_grid_{slug}_M5_B14400_A3200_zero_q", "grid_zero_q", T, Id, Iq, rpm,
                    5, 1.25, 0.10, 3200, wd_b14400_src, "V6c-Gold zero-q 200rpm attempt 3 (M5_B14400_A3200)",
                    band_sides=14400,
                ))
                zero_q_hi_ladders.append(dict(coordinate=list(k), slug=slug, attempts=attempts))
            elif abs(rpm) == 500:
                attempts.append(make_job(
                    f"h22a_v6c_grid_{slug}_M5_B14400_A3200_zero_q", "grid_zero_q", T, Id, Iq, rpm,
                    5, 1.25, 0.10, 3200, wd_b14400_src, "V6c-Gold zero-q 500rpm (M5_B14400_A3200)",
                    band_sides=14400,
                ))
                zero_q_hi_ladders.append(dict(coordinate=list(k), slug=slug, attempts=attempts))
            else:
                raise AssertionError(k)
            all_jobs.extend(attempts)
        else:
            job = make_job(
                f"h22a_v6c_grid_{slug}_M1_A800", "grid_nonzero", T, Id, Iq, rpm,
                1, 5, 0.5, 800, wd_grid_src, "V6c-Gold non-zero-q training node (M1_A800)",
            )
            nonzero_grid_jobs.append(job)
            all_jobs.append(job)

    blind_jobs = []
    for k in HOLDOUT:
        T, Id, Iq, rpm = k
        slug = coord_slug(T, Id, Iq, rpm)
        job = make_job(
            f"h22a_v6c_blind_{slug}_M1_A800", "blind", T, Id, Iq, rpm,
            1, 5, 0.5, 800, wd_grid_src, "V6c-Gold fresh unopened blind holdout (M1_A800)",
        )
        blind_jobs.append(job)
        all_jobs.append(job)

    assert len(zero_q_hi_ladders) == 15
    assert tuple(zero_q_hi_ladders[0]["coordinate"]) == (60, -2, 0, -200)
    assert len(nonzero_grid_jobs) == 346
    assert len(blind_jobs) == 8

    mat_sources = [source(MAT_DIR / f"N38AH_{T}C.json") for T in (20, 60, 80, 100, 120)]
    sources = _dedup_sources([
        source(V5_LOCK),
        source(V5_RESULT),
        source(PILOT1A_RESULT),
        source(V6_PLAN),
        source(V6B_PLAN),
        source(CPP_PROOF),
        dll_src,
        source(Path(__file__)),
        source(D34 / "g4_cpp/g4_signed_loss_kernel_v2.h"),
        source(D34 / "g4_cpp/h22_contact_loss_port_v2.py"),
        source(D34 / "g4_cpp/h22_S_closedloop_ports_v6c.py"),
        wd_grid_src,
        source(WORKER_GRID),
        wd_b7200_src,
        source(WORKER_B7200),
        source(BUILDER_B7200),
        wd_b14400_src,
        source(WORKER_B14400),
        source(BUILDER_B14400),
        source(MEMORY_MONITOR),
        source(HERE / "h22_S_loss_precision_raw_v2.py"),
        source(HERE / "h22_S_loss_precision_interval_v2.py"),
        source(HERE / "h22_S_loss_precision_runner_v2.py"),
        *mat_sources,
    ])

    write_new(PLAN, dict(
        schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3",
        utc=utc(),
        purpose="H22 V6c-Gold (4T x 2Id x 9Iq x 6rpm = 432 grid + 4 refine + 8 fresh unopened blind) resuming cleanly after FlexNet -97,121 recovery",
        axes=[list(ax) for ax in GRID],
        holdout_coordinates=[list(k) for k in HOLDOUT],
        components=list(COMPONENTS),
        loss_kernel_law=LAW_V2,
        compiled_signed_loss_evaluator=dll_src,
        jobs=all_jobs,
        groups={j["group"]: 1 for j in all_jobs},
        reused_grid_nodes=[reused_grid[k] for k in grid_keys if k in reused_grid],
        reused_refinements=reused_refine,
        zero_q_hi_ladders=zero_q_hi_ladders,
        nonzero_grid_jobs=nonzero_grid_jobs,
        blind_jobs=blind_jobs,
        source_manifest=sources,
        independently_reused_sources=[],
        reused_training_count=71,
        new_zero_q_hi_count=15,
        new_nonzero_grid_count=346,
        fresh_unopened_blind_count=8,
        preserved_v6b_flexnet_failed_attempt=dict(
            label=PRIOR_V6B_FLEXNET_FAIL_LABEL,
            watchdog_result=source(Path(prior_flex_job["watchdog_result"])),
        ),
        original_5pct_field_gate_unchanged=True,
        original_5pct_holdout_gate_unchanged=True,
        independent_data_unopened=True,
        G4_pass=False,
    ))
    guard()
    print(
        f"H22_V6C_GOLD_PREFLIGHT grid=432 reused=71 zqhi=15 nz=346 blind=8 {PLAN}",
        flush=True,
    )


def native_map_v2(data, dll):
    from g4_signed_loss_backend_v1 import SignedLossBackend, SignedLossSpec
    from h22_S_closedloop_ports_v6c import NativeSignedLossV2
    omega = tuple(rpm * math.pi / 30 for rpm in GRID[-1])
    values = np.asarray(data["loss_W"])
    spec = SignedLossSpec(
        *GRID[:3], omega, values, REGULARIZATION_RAD_S,
        dict(scope="Conditional_Maxwell_calibrated_loss_v6c_before_acceptance"),
        low_speed_law=LAW_V2,
    )
    check_sources([dll])
    return NativeSignedLossV2(SignedLossBackend(dll["path"]), spec)


def _count_completed_grid(plan):
    done = len(plan["reused_grid_nodes"])
    for item in plan["zero_q_hi_ladders"]:
        if (AUDITS / f"zero_q_{item['slug']}.json").is_file():
            done += 1
    for job in plan["nonzero_grid_jobs"]:
        if (AUDITS / f"{job['label']}.json").is_file():
            done += 1
    return done


def _count_completed_blind(plan):
    return sum(1 for j in plan["blind_jobs"] if (AUDITS / f"{j['label']}.json").is_file())


def run_zero_q_ladders(plan, tag, ladders, phase_label, baseline):
    for item in ladders:
        coord = tuple(item["coordinate"])
        packet = AUDITS / f"zero_q_{item['slug']}.json"
        if packet.is_file():
            rec = read(packet)
            assert tuple(rec["coordinate"]) == coord and rec["passed"]
            continue
        evidence = []
        selected = None
        for job in item["attempts"]:
            label = job["label"]
            progress = dict(
                utc=utc(),
                phase=phase_label,
                completed_grid_nodes=_count_completed_grid(plan),
                total_grid_nodes=432,
                completed_blind_nodes=_count_completed_blind(plan),
                total_blind_nodes=8,
                active_label=label,
            )
            atomic_snapshot(PROGRESS, dict(progress, status="running"))
            try:
                state = previous_attempt(job)[0]
                if state == "PENDING":
                    why, _ = available_to_start(live_resources(), baseline, [])
                    if why:
                        raise RuntimeError(why)
                    try:
                        native_run(PLAN, tag + "_" + label, [job["group"]], workers=1, max_new=1)
                    except SystemExit:
                        # Expected when single-case 5% field-balance fails on a coarse attempt;
                        # preserve evidence and escalate to next mesh/band tier if COMPLETED cleanly.
                        if previous_attempt(job)[0] != "COMPLETED":
                            raise
                assert previous_attempt(job)[0] == "COMPLETED", label
                audited = audit_completed_job(job)
                saved = check_saved_decimal(job)
                native = audited["loss"]
                assert slot_key(native) == coord and native["native_axis_value_hashes_exact"]
                evidence.append(dict(
                    job=job["params"],
                    label=label,
                    mesh=job["mesh_level"],
                    case=native,
                    configuration=saved,
                    passed=audited["passed"],
                ))
                if audited["passed"]:
                    selected = evidence[-1]
                    break
            except (Exception, SystemExit) as err:
                atomic_snapshot(PROGRESS, dict(
                    progress, status="stopped_with_evidence_preserved",
                    blocked_at=label, error=repr(err),
                ))
                raise
        if selected is None:
            err_msg = f"ZERO_Q_ALL_LADDER_ATTEMPTS_FAILED_5PCT_GATE_{item['slug']}"
            atomic_snapshot(PROGRESS, dict(
                utc=utc(), phase=phase_label,
                completed_grid_nodes=_count_completed_grid(plan),
                total_grid_nodes=432,
                completed_blind_nodes=_count_completed_blind(plan),
                total_blind_nodes=8,
                status="stopped_with_evidence_preserved",
                blocked_at=item["slug"],
                error=err_msg,
            ))
            raise RuntimeError(err_msg)
        write_new(packet, dict(
            coordinate=list(coord),
            slug=item["slug"],
            phase="grid",
            passed=True,
            selected_label=selected["label"],
            mesh=selected["mesh"],
            job=selected["job"],
            case=selected["case"],
            configuration=selected["configuration"],
            all_attempts=evidence,
        ))


def run_single_jobs(plan, tag, jobs, phase_label, baseline):
    for job in jobs:
        label = job["label"]
        packet = AUDITS / f"{label}.json"
        if packet.is_file():
            assert read(packet)["job"] == job["params"] and previous_attempt(job)[0] == "COMPLETED"
            continue
        progress = dict(
            utc=utc(),
            phase=phase_label,
            completed_grid_nodes=_count_completed_grid(plan),
            total_grid_nodes=432,
            completed_blind_nodes=_count_completed_blind(plan),
            total_blind_nodes=8,
            active_label=label,
        )
        atomic_snapshot(PROGRESS, dict(progress, status="running"))
        try:
            state = previous_attempt(job)[0]
            if state == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                native_run(PLAN, tag + "_" + label, [job["group"]], workers=1, max_new=1)
            assert previous_attempt(job)[0] == "COMPLETED", label
            audited = audit_completed_job(job)
            saved = check_saved_decimal(job)
            assert audited["passed"] and audited["loss"]["native_axis_value_hashes_exact"], (label, audited["loss"]["gates"])
            write_new(packet, dict(
                job=job["params"],
                case=audited["loss"],
                mesh=job["mesh_level"],
                configuration=saved,
                phase="blind" if phase_label == "blind" else "grid",
            ))
        except (Exception, SystemExit) as err:
            atomic_snapshot(PROGRESS, dict(
                progress, status="stopped_with_evidence_preserved",
                blocked_at=label, error=repr(err),
            ))
            raise


def freeze(plan):
    measured = {}
    training_receipts = []

    # 1. Reused 71 training receipts (48 v5 grid + 6 pilot1a + 16 v6 +-50 rpm + 1 v6b B14400)
    for item in plan["reused_grid_nodes"]:
        ref = item["receipt"]
        check_sources([ref])
        rec = read(ref["path"])
        c = rec["case"]
        k = slot_key(c)
        assert k not in measured and c["finite_case_numeric_pass"] and c["H_snapshot_bound"]["coverage_pass"]
        if item["origin"] in ("v6_zero_q_50", "v6b_zero_q_hi"):
            check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        measured[k] = c
        training_receipts.append(ref)

    # 2. Newly measured 15 zero-q hi coordinates
    for item in plan["zero_q_hi_ladders"]:
        fpath = AUDITS / f"zero_q_{item['slug']}.json"
        rec = read(fpath)
        c = rec["case"]
        k = slot_key(c)
        assert rec["passed"] and k == tuple(item["coordinate"]) and k not in measured
        check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        measured[k] = c
        training_receipts.append(source(fpath))

    # 3. Newly measured 346 non-zero-q coordinates
    for job in plan["nonzero_grid_jobs"]:
        fpath = AUDITS / f"{job['label']}.json"
        rec = read(fpath)
        c = rec["case"]
        k = slot_key(c)
        assert rec["job"] == job["params"] and k not in measured
        check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        measured[k] = c
        training_receipts.append(source(fpath))

    # 4. Reused 4 refinement receipts
    refinements = []
    for item in plan["reused_refinements"]:
        ref = item["receipt"]
        check_sources([ref])
        rec = read(ref["path"])
        refinements.append(rec)
        training_receipts.append(ref)

    keys = list(itertools.product(*GRID))
    assert len(measured) == len(keys) == 432 and len(training_receipts) == 436
    fits = np.asarray([[measured[k]["samples"][comp]["mean"] for comp in COMPONENTS] for k in keys])
    values = fits.reshape(*(len(v) for v in GRID), len(COMPONENTS)).tolist()

    comparison = []
    for k in REFINE:
        h = {r["mesh"]: r["case"] for r in refinements if slot_key(r["case"]) == k}
        assert set(h) == {1, 2}
        comparison.append(dict(target=list(k), time=difference(measured[k], h[1]), mesh=difference(h[1], h[2])))
    valid = all(x["time"]["converged"] and x["mesh"]["converged"] for x in comparison)

    rejected = None
    if valid:
        try:
            native = native_map_v2(dict(loss_W=values), plan["compiled_signed_loss_evaluator"])
            try:
                for k in keys:
                    got = native.evaluate(*k[:3], k[3] * math.pi / 30)[:3]
                    exp = [measured[k]["samples"][f]["mean"] for f in COMPONENTS]
                    assert np.max(np.abs(got - exp)) < 1e-9, (k, got, exp)
            finally:
                native.close()
        except (ValueError, RuntimeError, AssertionError) as err:
            rejected = repr(err)

    ready = bool(valid and rejected is None)
    # Strict zero-leakage gate: ALL 8 blind jobs must still be PENDING before sealing LOCK
    assert all(previous_attempt(j)[0] == "PENDING" for j in plan["blind_jobs"])
    write_new(LOCK, dict(
        utc=utc(),
        manifest=source(PLAN),
        loss_kernel_law=LAW_V2,
        compiled_signed_loss_evaluator=plan["compiled_signed_loss_evaluator"],
        training_receipts=training_receipts,
        regularization_rad_s=REGULARIZATION_RAD_S,
        axes=[list(ax) for ax in GRID],
        components=list(COMPONENTS),
        loss_W=values,
        field_values_hash=canonical_hash(values),
        time_mesh_checks=comparison,
        passive_native_factory_error=rejected,
        ready_for_independent_native_points=ready,
        blind_outcomes_opened=False,
        dynamic_map_accepted=False,
        G4_pass=False,
    ))
    print("H22_SIGNED_LOSS_V6C_432_GRID_PRE_HOLDOUT", ready, rejected, LOCK, flush=True)
    if not ready:
        raise SystemExit("V6c mesh, time or passive loss law gate failed")


def score(plan):
    locked = read(LOCK)
    assert locked["ready_for_independent_native_points"] and not locked["blind_outcomes_opened"]
    assert locked["manifest"] == source(PLAN) and locked["field_values_hash"] == canonical_hash(locked["loss_W"])
    check_sources(locked["training_receipts"])

    raw = []
    for job in plan["blind_jobs"]:
        fpath = AUDITS / f"{job['label']}.json"
        rec = read(fpath)
        assert rec["job"] == job["params"] and rec["phase"] == "blind" and rec["mesh"] == job["mesh_level"]
        c, native = rec["case"], rec["configuration"]
        check_sources([c[x] for x in ("native_axes", "raw_waveform", "native_project", "watchdog_result", "worker_result")])
        check_sources([native["project"]] + [r["source"] for r in native["profiles"]])
        raw.append(dict(receipt=source(fpath), **rec))
    assert len(raw) == 8 and {slot_key(e["case"]) for e in raw} == set(HOLDOUT)

    law = native_map_v2(locked, plan["compiled_signed_loss_evaluator"])
    residuals = []
    try:
        for entry in raw:
            row = entry["case"]
            k = slot_key(row)
            expected = np.array([row["samples"][f]["mean"] for f in COMPONENTS])
            predicted = law.evaluate(*k[:3], k[3] * math.pi / 30)[:3]
            relative = np.abs(predicted - expected) / np.maximum(np.abs(expected), 1e-4)
            signed_rel = (predicted - expected) / np.maximum(np.abs(expected), 1e-4)
            residuals.append(dict(
                coordinates=list(k),
                observed_W=expected.tolist(),
                predicted_W=predicted.tolist(),
                relative_error=relative.tolist(),
                signed_relative_error=signed_rel.tolist(),
                passed=bool(np.max(relative) <= PER_COMPONENT_LIMIT),
            ))
    finally:
        law.close()

    accepted = bool(all(r["passed"] for r in residuals))
    max_by_comp = {
        comp: float(max(r["relative_error"][i] for r in residuals))
        for i, comp in enumerate(COMPONENTS)
    }
    write_new(RESULT, dict(
        utc=utc(),
        model=source(LOCK),
        manifest=source(PLAN),
        loss_kernel_law=LAW_V2,
        independent_native_receipts=[e["receipt"] for e in raw],
        per_component_relative_limit=PER_COMPONENT_LIMIT,
        max_relative_error_by_component=max_by_comp,
        passed_blind_count=sum(1 for r in residuals if r["passed"]),
        total_blind_count=len(residuals),
        independent_checks=residuals,
        conditional_dynamic_loss_accepted=accepted,
        model_scope="Conditional Maxwell V6c-Gold (432 grid + kernel v2 + B14400 high-speed zero-q) verified on 8 fresh unopened blind points",
        real_thermal_validated=False,
        G4_pass=False,
    ))
    atomic_snapshot(PROGRESS, dict(
        utc=utc(),
        phase="blind_v6c",
        completed_grid_nodes=432,
        total_grid_nodes=432,
        completed_blind_nodes=8,
        total_blind_nodes=8,
        status="accepted" if accepted else "independent_loss_failed",
        max_relative_error_by_component=max_by_comp,
        result=source(RESULT),
    ))
    print("H22_SIGNED_LOSS_V6C_VALIDATION", accepted, max_by_comp, RESULT, flush=True)
    if not accepted:
        raise SystemExit("H22 V6c-Gold blind dynamic loss validation failed 5% gate")


def run_all(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    plan = read(PLAN)
    check_sources(plan["source_manifest"])
    AUDITS.mkdir(parents=True, exist_ok=True)
    baseline = live_resources()

    if not LOCK.exists():
        # Order: 15 remaining +-200/500 zero-q -> 346 fast non-zero-q -> freeze lock
        run_zero_q_ladders(plan, tag, plan["zero_q_hi_ladders"], "v6c_zero_q_hi", baseline)
        run_single_jobs(plan, tag, plan["nonzero_grid_jobs"], "v6c_nonzero_grid", baseline)
        freeze(plan)

    if not RESULT.exists():
        run_single_jobs(plan, tag, plan["blind_jobs"], "blind", baseline)
        score(plan)
    guard()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    args = ap.parse_args()
    if args.prepare:
        prepare()
    else:
        run_all(args.tag)
