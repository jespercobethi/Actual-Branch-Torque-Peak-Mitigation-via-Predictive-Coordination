"""Estimate the pending native queue footprint from measured source sizes."""
import argparse
from collections import defaultdict
import math
from pathlib import Path
import shutil

from g4_native_evidence_v3 import source, write_new
from g4_native_queue_runner_v3 import GIB, live_resources, previous_attempt
from g34_common import W34, guard, read, utc


WORK = W34 / "g4"
CLUSTER = 4096


def footprint(root):
    amount = count = rounded = skipped = 0
    for path in root.rglob("*"):
        try:
            if path.is_file():
                size = path.stat().st_size
                amount += size
                rounded += math.ceil(size / CLUSTER) * CLUSTER
                count += 1
        except FileNotFoundError:
            skipped += 1
    return dict(path=str(root), files=count, logical_bytes=amount, rounded_4KiB_bytes=rounded,
                concurrent_vanished_files=skipped)


def combine(first, second):
    return {key: first[key] + second[key] for key in ("files", "logical_bytes", "rounded_4KiB_bytes")}


def main(manifest_path, output):
    guard()
    assert output.resolve().is_relative_to(WORK.resolve())
    manifest = read(manifest_path)
    representative_static = []
    for folder in sorted((WORK / "native_chunks_v2").glob("g4_c24_*")) + sorted((WORK / "native_chunks_v2").glob("g4_probe_ref_*")):
        result = read(folder / "worker_result.json")
        data = combine(footprint(folder), footprint(WORK / "chunk_control_v2" / folder.name))
        representative_static.append(dict(label=folder.name, solved_points=len(result["points"]), **data))
    representative_loss = []
    for version in (1, 2):
        for folder in sorted((WORK / f"native_loss_v{version}").glob("g4_loss_*")):
            if not (folder / "worker_result.json").exists():
                continue
            result = read(folder / "worker_result.json")
            if result["status"] != "COMPLETE_SIGNED500_FINITE_LOSS_CASE":
                continue
            data = combine(footprint(folder), footprint(WORK / f"loss_control_v{version}" / folder.name))
            representative_loss.append(dict(label=folder.name, dt_s=result["job"]["dt_s"], **data))
    assert representative_static and any(row["dt_s"] == 0.00005 for row in representative_loss)
    static_anchor = max(math.ceil(row["rounded_4KiB_bytes"] / row["solved_points"]) for row in representative_static)
    fine_loss_anchor = max(row["rounded_4KiB_bytes"] for row in representative_loss if row["dt_s"] == 0.00005)
    projected = defaultdict(lambda: dict(jobs=0, points=0, estimated_new_bytes=0))
    for job in manifest["jobs"]:
        state, _ = previous_attempt(job)
        if state == "COMPLETED":
            continue
        if job["kind"] == "static":
            mesh_allowance = {1: 1, 2: 2, 3: 4}[job["mesh_level"]]
            estimate = math.ceil(static_anchor * job["points"] * mesh_allowance * 1.25)
        else:
            mesh_allowance = {1: 1, 2: 2, 3: 4}[job["mesh_level"]]
            estimate = math.ceil(fine_loss_anchor * mesh_allowance * 1.5)
        row = projected[job["group"]]
        row["jobs"] += 1
        row["points"] += job["points"]
        row["estimated_new_bytes"] += estimate
    total_new = sum(row["estimated_new_bytes"] for row in projected.values())
    present = footprint(W34)
    available = live_resources()
    free_C = shutil.disk_usage("C:/").free
    free_E = shutil.disk_usage("E:/").free
    estimated_total = present["rounded_4KiB_bytes"] + total_new
    report = dict(schema="B_G4_NATIVE_STORAGE_PLAN_FROM_ACTUAL_BYTES_V3", utc=utc(),
                  manifest=source(manifest_path), present_G34_E=present,
                  measured_static_native_and_watchdog=representative_static,
                  measured_loss_native_and_watchdog=representative_loss,
                  missing_by_group=dict(projected), estimated_additional_native_bytes=total_new,
                  estimated_G34_total_after_native_only_bytes=estimated_total,
                  estimated_remaining_within_30GiB_after_native_only_bytes=30 * GIB - estimated_total,
                  E_free_bytes=free_E, C_free_bytes=free_C,
                  current_physical_free_KiB=available["physical_free_KiB"],
                  current_C_pagefile_allocated_MiB=available["C_pagefile_allocated_MiB"],
                  assumed_file_rounding_bytes=CLUSTER, qualification="planning estimate, not an NTFS allocation measurement",
                  assumptions=["Static 125% of maximum measured rounded 4KiB bytes/point; M2/M3 multipliers 2/4 until measured.",
                               "Loss 150% of measured 50us M1 bytes even for 100us; M2/M3 multipliers 2/4 until measured.",
                               "Current complete and active outputs stay in E footprint; active job's full residual budget counted conservatively.",
                               "No raw trajectory/control predictions or 25us follow-ups estimated here.",
                               "Runner refuses to start new job below 3 GiB free physical or 30 GiB free E; W34 cap 30 GiB."],
                  native_plan_below_30GiB_W34=estimated_total < 30 * GIB, G4_pass=False)
    write_new(output, report)
    print(f"NATIVE_STORAGE present_rounded={present['rounded_4KiB_bytes']/GIB:.3f}GiB "
          f"pending_native_estimate={total_new/GIB:.3f}GiB total_native_only={estimated_total/GIB:.3f}GiB "
          f"remaining_30GiB={report['estimated_remaining_within_30GiB_after_native_only_bytes']/GIB:.3f}GiB {output}", flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.manifest, args.output)
