"""Bounded native queue with durable attempts, explicit quality gates and read-only resume."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import numpy as np

from g4_native_queue_plan_v3 import STATIC_ANCHORS, WORK, point_key, static_row
from h22_S_loss_precision_interval_v1 import signed_loss_case, source, write_new
from g34_common import W34, guard, read, sha, utc


GIB = 1024 ** 3
CONTROL = WORK / "queue_control_v3"
NATIVE = {"ansysedt.exe", "maxwell2d.exe", "maxwell2dcomengine.exe", "matlab.exe"}


def check_sources(rows):
    for row in rows:
        assert sha(row["path"]) == row["sha256"], row["path"]


def live_resources():
    script = (
        "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); "
        "$os=Get-CimInstance Win32_OperatingSystem; "
        "$pg=Get-CimInstance Win32_PageFileUsage | Where-Object Name -like 'C:*'; "
        "$native=Get-CimInstance Win32_Process | Where-Object Name -in @("
        "'ansysedt.exe','maxwell2d.exe','maxwell2dcomengine.exe','matlab.exe') | "
        "Select-Object Name,ProcessId,ParentProcessId; "
        "$tree=Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId; "
        "@{physical_free_KiB=$os.FreePhysicalMemory;physical_total_KiB=$os.TotalVisibleMemorySize;"
        "C_pagefile_allocated_MiB=($pg|Measure-Object AllocatedBaseSize -Sum).Sum;"
        "C_pagefile_used_MiB=($pg|Measure-Object CurrentUsage -Sum).Sum;native=@($native);tree=@($tree)}"
        "|ConvertTo-Json -Compress -Depth 4"
    )
    process = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True,
                             timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    process.check_returncode()
    resources = json.loads(process.stdout.decode("utf-8-sig"))
    resources["C_free_bytes"] = shutil.disk_usage("C:/").free
    resources["E_free_bytes"] = shutil.disk_usage("E:/").free
    resources["utc"] = utc()
    return resources


def available_to_start(resources, baseline, active):
    owned = {entry["pid"] for entry in active}
    while True:
        children = {item["ProcessId"] for item in resources["tree"] if item["ParentProcessId"] in owned}
        if children.issubset(owned):
            break
        owned.update(children)
    unknown = [item for item in resources["native"] if item["ProcessId"] not in owned]
    if unknown:
        return "NON_QUEUE_MATLAB_OR_AEDT_PRESENT", unknown
    if resources["physical_free_KiB"] < 3.0 * 1024 ** 2:
        return "PHYSICAL_RAM_HEADROOM_BELOW_3_GIB", []
    if (resources["C_pagefile_allocated_MiB"] or 0) > (baseline["C_pagefile_allocated_MiB"] or 0) + 64:
        return "C_PAGEFILE_GREW_SINCE_QUEUE_PREFLIGHT", []
    if resources["C_free_bytes"] < baseline["C_free_bytes"] - GIB:
        return "C_FREE_SPACE_DROPPED_BY_MORE_THAN_1_GIB", []
    if resources["E_free_bytes"] < 30 * GIB:
        return "E_FREE_SPACE_BELOW_30_GIB", []
    total = sum(file.stat().st_size for file in W34.rglob("*") if file.is_file())
    if total + GIB > 30 * GIB:
        return "G34_ESTIMATED_WORKSPACE_CAP_30_GIB", []
    return None, []


def previous_attempt(job):
    result = Path(job["native_result"])
    watchdog = Path(job["watchdog_result"])
    if not watchdog.exists():
        return "INCOMPLETE_PRIOR_ATTEMPT" if result.parent.exists() or watchdog.parent.exists() else "PENDING", None
    receipt = read(watchdog)
    if not receipt.get("complete") or receipt["actual_exit_code"] != 0:
        return "FAILED_PRIOR_WATCHDOG", source(watchdog)
    if not result.is_file():
        return "MISSING_NATIVE_RESULT", source(watchdog)
    assert receipt["job_sha256"] == job["params"]["sha256"]
    assert Path(receipt["worker_result"]).resolve() == result.resolve()
    assert sha(receipt["log"]) == receipt["log_sha256"]
    return "COMPLETED", dict(native_result=source(result), watchdog_result=source(watchdog))


def audit_completed_job(job):
    path = Path(job["native_result"])
    if job["kind"] == "loss":
        row = signed_loss_case(path, Path(job["watchdog_result"]))
        optional_H = row["H_snapshot_bound"]
        passes_H = job["mesh_level"] == 1 and row["time_step_s"] == 0.0001 and not optional_H["present"] or optional_H["coverage_pass"]
        return dict(passed=row["finite_case_numeric_pass"] and passes_H, loss=row, rows=[])
    run = read(path)
    expected = read(job["params"]["path"])
    assert run["status"] == "COMPLETE_BOUNDED_NATIVE_CHUNK"
    assert run["job_sha256"] == job["params"]["sha256"]
    assert run["old_variation_hashes_exact"] and len(run["points"]) == len(expected["points"]) == job["points"]
    assert sha(run["project"]) == run["project_sha256"]
    rows = []
    for original, planned in zip(run["points"], expected["points"]):
        assert all(original[name] == planned[name] for name in ("id_A", "iq_A", "angle_deg"))
        assert original["tilt_deg"] == job["tilt_deg"] and original["temperature_C"] == job["temperature_C"]
        assert original["steel_mm"] == expected["steel_mm"] and original["gap_mm"] == expected["gap_mm"]
        rows.append(static_row(original, path, job["mesh_level"]))
    return dict(passed=all(row["finite_static_checks_pass"] and row["H_snapshot_bound"]["coverage_pass"] for row in rows), rows=rows)


def relative_vector(left, right, floor):
    return float(np.linalg.norm(np.asarray(left) - np.asarray(right)) / max(np.linalg.norm(right), floor))


def static_mesh_gate(manifest):
    refs = [row for row in manifest["static_role_assignments"] if row["role"] == "static_mesh_anchor"]
    jobs = {job["label"]: job for job in manifest["jobs"]}
    parsed = {}
    points = {}
    for item in refs:
        if item["origin"] == "independently_verified_reuse":
            row = manifest["independently_reused_rows"][item["reuse_index"]]
            assert sha(row["raw_waveform"]["path"]) == row["raw_waveform"]["sha256"]
        else:
            label = item["label"]
            if label not in parsed:
                status, _ = previous_attempt(jobs[label])
                if status != "COMPLETED":
                    return dict(passed=False, status="STATIC_ANCHORS_INCOMPLETE", first_pending_or_failed=label)
                parsed[label] = audit_completed_job(jobs[label])
            row = parsed[label]["rows"][item["point_index"]]
        coord = point_key(item["tilt_deg"], item["temperature_C"], item["mesh_level"], item["point"])
        assert coord == point_key(row["tilt_deg"], row["temperature_C"], row["mesh_level"], row)
        points[coord] = row
    comparisons = []
    for tilt in manifest["motors"]:
        for temperature in (20, 120):
            all_rows = [[points[point_key(tilt, temperature, mesh, dict(zip(
                ("id_A", "iq_A", "angle_deg"), coordinates)))] for coordinates in STATIC_ANCHORS] for mesh in (1, 2, 3)]

            def incremental(rows):
                flux = [np.asarray(row["lambda_dq_Wb"]) for row in rows]
                return np.column_stack([(flux[1] - flux[0]) / 4, (flux[3] - flux[2]) / 4])

            finest = all_rows[2]
            for level, coarser in enumerate(all_rows[:2], start=1):
                flux_errors = [relative_vector(left["lambda_dq_Wb"], right["lambda_dq_Wb"], 1e-6) for left, right in zip(coarser, finest)]
                torque_errors = [relative_vector(left["Te_Nm"], right["Te_Nm"], 1) for left, right in zip(coarser, finest)]
                incremental_error = relative_vector(incremental(coarser), incremental(finest), 1e-9)
                fields_pass = all(row["finite_static_checks_pass"] and row["H_snapshot_bound"]["coverage_pass"] for row in coarser + finest)
                comparisons.append(dict(tilt_deg=tilt, temperature_C=temperature, compared_mesh=level,
                    reference_mesh=3, flux_errors=flux_errors, torque_errors=torque_errors,
                    incremental_dq_relative=incremental_error, incremental_dq_H=incremental(coarser).tolist(),
                    finest_incremental_dq_H=incremental(finest).tolist(), field_checks=fields_pass,
                    passed=bool(max(flux_errors) <= 0.02 and max(torque_errors) <= 0.02 and incremental_error <= 0.03 and fields_pass)))
    return dict(passed=all(row["passed"] for row in comparisons), status="THREE_MESH_ANCHORS_EVALUATED",
                comparison_coordinates=STATIC_ANCHORS, point_checks=comparisons,
                absolute_torque_normalization_floor_Nm=1, relative_gates=dict(flux=0.02, torque=0.02, incremental_dq=0.03))


def loss_time_anchor_gate(manifest):
    pairs = {}
    for job in manifest["jobs"]:
        if job["group"] != "loss_temporal_anchor":
            continue
        status, _ = previous_attempt(job)
        if status != "COMPLETED":
            return dict(passed=False, status="TEMPORAL_ANCHORS_INCOMPLETE", first_pending_or_failed=job["label"])
        detail = audit_completed_job(job)
        row = detail["loss"]
        pairs.setdefault(row["tilt_deg"], {})[row["time_step_s"]] = detail
    comparisons = []
    for tilt, pair in pairs.items():
        coarse, fine = pair[0.0001], pair[0.00005]
        errors = {key: relative_vector(coarse["loss"]["samples"][key]["mean"], fine["loss"]["samples"][key]["mean"], 1e-4)
                  for key in ("stator_core_W", "rotor_core_W", "PM_eddy_W")}
        flux_error = relative_vector(coarse["loss"]["flux_mean_dq_Wb"], fine["loss"]["flux_mean_dq_Wb"], 1e-6)
        torque_error = relative_vector(coarse["loss"]["samples"]["native_moving_torque_Nm"]["mean"],
                                       fine["loss"]["samples"]["native_moving_torque_Nm"]["mean"], 1)
        comparisons.append(dict(tilt_deg=tilt, mean_loss_relative=errors, mean_flux_relative=flux_error,
                                mean_torque_relative=torque_error, passed=bool(coarse["passed"] and fine["passed"]
                                and max(errors.values()) <= 0.05 and flux_error <= 0.02 and torque_error <= 0.02)))
    assert len(comparisons) == 2
    return dict(passed=all(row["passed"] for row in comparisons), status="TEMPORAL_ANCHORS_EVALUATED",
                comparisons=comparisons, original_frozen_25us_refinement_if_needed=True)


def atomic_snapshot(path, payload):
    pending = path.with_suffix(path.suffix + ".pending")
    pending.write_text(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    pending.replace(path)


def run(manifest_path, tag, groups, workers, max_new):
    guard()
    assert 1 <= workers <= 2 and max_new >= 0 and re.fullmatch(r"[a-zA-Z0-9_]+", tag)
    manifest = read(manifest_path)
    assert manifest["schema"] == "B_G4_NATIVE_RESUMABLE_QUEUE_V3"
    assert set(groups).issubset(manifest["groups"]) and len(set(groups)) == len(groups)
    sources = manifest["source_manifest"] + manifest["independently_reused_sources"]
    check_sources(sources)
    CONTROL.mkdir(parents=True, exist_ok=True)
    folder = CONTROL / tag
    folder.mkdir(exist_ok=False)
    lock = CONTROL / "active.lock"
    write_new(lock, dict(pid=os.getpid(), utc=utc(), tag=tag, manifest=source(manifest_path)))
    baseline = live_resources()
    run_info = dict(utc=utc(), pid=os.getpid(), tag=tag, manifest=source(manifest_path), groups=groups,
                    maximum_workers=workers, maximum_new_jobs=max_new,
                    preflight_resources={key: value for key, value in baseline.items() if key != "tree"}, G4_pass=False)
    write_new(folder / "launch.json", run_info)
    active = []
    completed = []
    skipped = []
    started = 0
    stopping = None
    pending = []
    last_resource = baseline

    def snapshot(status):
        return dict(run_info, updated_utc=utc(), status=status, completed=completed, preexisting_complete=skipped,
                    active=[dict(label=item["job"]["label"], pid=item["pid"]) for item in active],
                    pending=[job["label"] for job in pending], stop_reason=stopping,
                    latest_resources={key: value for key, value in last_resource.items() if key != "tree"})

    try:
        for group_index, group in enumerate(groups):
            if stopping:
                break
            pending = [job for job in manifest["jobs"] if job["group"] == group]
            if group.startswith("map_"):
                gate = static_mesh_gate(manifest)
                write_new(folder / f"gate_{group_index:02d}_static_mesh.json", gate)
                if not gate["passed"]:
                    stopping = "MAP_BLOCKED_BY_THREE_MESH_ANCHOR_GATE"
                    break
            if group in ("loss_corner_fine", "loss_mesh_anchor"):
                gate = loss_time_anchor_gate(manifest)
                write_new(folder / f"gate_{group_index:02d}_loss_time.json", gate)
                if not gate["passed"]:
                    stopping = "FINE_LOSS_SWEEP_BLOCKED_BY_MATCHED_ANGLE_ANCHOR_GATE"
                    break
            while pending or active:
                while pending and len(active) < workers and not stopping:
                    job = pending[0]
                    status, metadata = previous_attempt(job)
                    if status == "COMPLETED":
                        audited = audit_completed_job(job)
                        skipped.append(dict(label=job["label"], status=status, quality_pass=audited["passed"], **metadata))
                        pending.pop(0)
                        if not audited["passed"]:
                            stopping = "PRIOR_NUMERICAL_GATE_FAILURE_RETAINED_" + job["label"]
                        continue
                    if status != "PENDING":
                        stopping = status + "_" + job["label"]
                        break
                    if max_new and started >= max_new:
                        stopping = "EXPLICIT_NEW_JOB_LIMIT"
                        break
                    last_resource = live_resources()
                    stopping, _ = available_to_start(last_resource, baseline, active)
                    if (CONTROL / "pause.native_queue").is_file():
                        stopping = "EXPLICIT_NATIVE_PAUSE_FILE"
                    if stopping:
                        break
                    check_sources([job["params"], job["watchdog"]])
                    check_sources(manifest["source_manifest"])
                    log = folder / (job["label"] + ".log")
                    with log.open("xb") as out:
                        command = [sys.executable, "-B", "-X", "utf8", job["watchdog"]["path"], "--job", job["params"]["path"]]
                        process = subprocess.Popen(command, cwd=WORK, env=dict(os.environ), stdout=out, stderr=subprocess.STDOUT,
                                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    started += 1
                    active.append(dict(job=job, process=process, pid=process.pid, start=time.monotonic(), log=log))
                    pending.pop(0)
                    atomic_snapshot(folder / "live.json", snapshot("RUNNING"))
                    print(f"NATIVE_QUEUE_START {tag} {group} {job['label']} pid={process.pid}", flush=True)
                if not active:
                    break
                time.sleep(4)
                for item in active[:]:
                    process = item["process"]
                    code = process.poll()
                    if code is None:
                        continue
                    job = item["job"]
                    active.remove(item)
                    result = dict(label=job["label"], kind=job["kind"], utc=utc(), launch_pid=item["pid"], actual_exit_code=code,
                                  elapsed_s=time.monotonic()-item["start"], output_log=source(item["log"]))
                    status, metadata = previous_attempt(job)
                    result.update(receipt_status=status, native_sources=metadata)
                    try:
                        if code != 0 or status != "COMPLETED":
                            raise RuntimeError(status)
                        result["audit"] = audit_completed_job(job)
                        if not result["audit"]["passed"]:
                            stopping = "NEW_NUMERICAL_GATE_FAILURE_RETAINED_" + job["label"]
                    except (AssertionError, KeyError, OSError, ValueError, RuntimeError) as exc:
                        stopping = "NATIVE_FAILURE_OR_INVALID_ARTIFACTS_" + job["label"]
                        result["audit_error"] = repr(exc)
                    completed.append({key: value for key, value in result.items() if key != "audit"})
                    write_new(folder / (job["label"] + "_attempt.json"), result)
                    atomic_snapshot(folder / "live.json", snapshot("RUNNING"))
                    print(f"NATIVE_QUEUE_FINISH {tag} {job['label']} code={code} stopped={stopping}", flush=True)
                if stopping and not active:
                    break
        if stopping:
            final_status = "PAUSED_RESUMABLE" if stopping == "EXPLICIT_NEW_JOB_LIMIT" else "STOPPED_WITH_RETAINED_EVIDENCE"
        else:
            final_status = "COMPLETE_REQUESTED_GROUPS_ONLY"
        guard()
        record = snapshot(final_status)
        record["new_jobs_started"] = started
        write_new(folder / "result.json", record)
        atomic_snapshot(folder / "live.json", record)
        print(f"NATIVE_QUEUE_RESULT {tag} {final_status} {stopping or ''} new_jobs={started}", flush=True)
        if stopping and stopping != "EXPLICIT_NEW_JOB_LIMIT":
            raise SystemExit(1)
    finally:
        if not active:
            assert read(lock)["pid"] == os.getpid()
            lock.unlink()


def report_gates(manifest_path, output):
    guard()
    manifest = read(manifest_path)
    check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
    subtotal = dict(utc=utc(), manifest=source(manifest_path), mesh=static_mesh_gate(manifest),
                    loss_time=loss_time_anchor_gate(manifest), G4_pass=False, real_thermal_rating_pass=False)
    write_new(output, subtotal)
    print(json.dumps(subtotal, ensure_ascii=False, default=str), flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--tag")
    parser.add_argument("--groups", nargs="+")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--max-new", type=int, default=0)
    parser.add_argument("--report-gates", type=Path)
    args = parser.parse_args()
    assert args.manifest.resolve().is_relative_to(WORK.resolve())
    if args.report_gates:
        assert args.report_gates.resolve().is_relative_to(WORK.resolve())
        report_gates(args.manifest, args.report_gates)
    else:
        assert args.tag and args.groups
        run(args.manifest, args.tag, args.groups, args.workers, args.max_new)
