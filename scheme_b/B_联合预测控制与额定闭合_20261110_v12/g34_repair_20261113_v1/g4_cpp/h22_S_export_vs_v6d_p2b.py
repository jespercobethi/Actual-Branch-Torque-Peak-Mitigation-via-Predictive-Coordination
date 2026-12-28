"""Clean additive re-export and readback of registered independent H22 V/S inputs (v6d_p2b, Route A).

Preserves h22_S_formal_VS_private_input_receipt_v1.json (where all 96 files exported and passed
Python audit with audit_error=null, but MATLAB R2021b addons_registry_core.dll crashed with
0xC0000005 during process teardown) completely untouched, writes v2 receipt requiring strict
actual_exit_code == 0, and verifies 96/96 byte-for-byte SHA256 reproducibility against v1.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time

import numpy as np
import psutil

from g4_cpp_common import EVIDENCE, ROOT, WORK, guard, read, utc, write_new
from g4_native_queue_runner_v3 import check_sources, live_resources, source
from h22_S_dc_campaign_v6d_p2 import wait_slot
from h22_S_export_vs_v6d_p2 import AUTH, REGISTER, SOURCE, TEMPS, audit, freeze
from h22_S_nominal_binding_v1 import NEW, TASKS


PRIOR_V1_RECEIPT = NEW / "S_release/h22_S_formal_VS_private_input_receipt_v1.json"
RESULT = NEW / "S_release/h22_S_formal_VS_private_input_receipt_v2.json"


def verify_reproducibility_against_v1(final_stages):
    """Verify byte-for-byte SHA256 match of all 96 .bin files against v1 audited manifests."""
    v1 = read(PRIOR_V1_RECEIPT)
    assert v1["audit_error"] is None and len(v1["stages"]) == 2
    v1_map = {}
    for st in v1["stages"]:
        m = read(st["manifest"]["path"])
        for row in m["cases"]:
            v1_map[(st["stage"], row["case"])] = row["source"]["sha256"]
    matched = 0
    for st in final_stages:
        m = read(st["manifest"]["path"])
        for row in m["cases"]:
            key = (st["stage"], row["case"])
            assert key in v1_map and v1_map[key] == row["source"]["sha256"], (key, v1_map.get(key), row["source"]["sha256"])
            matched += 1
    assert matched == 96
    return matched


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    assert PRIOR_V1_RECEIPT.is_file()
    authority = freeze()
    wait_slot(live_resources(), "independent_inputs_v2")
    entries = [r for r in read(TASKS)["random_seeds"] if r["stage"] in TEMPS]
    assert {r["stage"]: r["count"] for r in entries} == {"validation": 80, "stress": 16}
    preferences = WORK / "_matlabprefs" / tag
    preferences.mkdir(parents=True, exist_ok=False)
    g1 = ROOT.parent / "G1_控制性能修复_20261109_v3"
    vendor = g1 / "source_g0/vendor/source"
    sources = [source(x) for x in (
        SOURCE, Path(__file__), g1 / "src/setup_g1.m",
        g1 / "source_g0/dependency/week3_matlab/+bweek3/sample.m", vendor / "+coord/case_config.m",
        vendor / "+pitch/parameters.m", vendor / "+pitch/reference.m", vendor / "+pitch/scenario_at.m", TASKS, REGISTER,
    )]
    destinations = {r["stage"]: WORK / "tasks" / f"{r['stage']}_{tag}" for r in entries}
    assert all(not p.exists() for p in destinations.values())
    env = dict(os.environ, MATLAB_PREFDIR=str(preferences), TEMP=str(WORK / "_temp"), TMP=str(WORK / "_temp"))
    cmd = "g4_settings=settings;addpath('" + SOURCE.parent.as_posix().replace("'", "''") + f"');{SOURCE.stem}('{tag}');pause(5);"
    native_log = ROOT / "logs" / f"{tag}.matlab.log"
    stdout = WORK / f"{tag}_matlab_stdout.log"
    args = ["E:/matlab/bin/matlab.exe", "-wait", "-noFigureWindows", "-batch", cmd, "-logfile", str(native_log)]
    final = []
    repro_matched = 0
    error = None
    with stdout.open("xb") as output:
        process = subprocess.Popen(
            args, cwd=WORK, env=env, stdout=output, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        start = time.monotonic()
        try:
            while not all((p / "matlab_draft_manifest.json").is_file() for p in destinations.values()):
                if process.poll() is not None or time.monotonic() - start > 600:
                    raise RuntimeError("MATLAB exited or timed out before independent V/S audit")
                time.sleep(.25)
            assert process.poll() is None
            final = [audit(r, destinations[r["stage"]], preferences, sources) for r in entries]
            repro_matched = verify_reproducibility_against_v1(final)
            check_sources([authority] + sources)
            (WORK / "tasks" / f"{tag}_audit_ok.flag").write_text("independent profiles verified\n", encoding="ascii")
        except Exception as err:
            error = repr(err)
            (WORK / "tasks" / f"{tag}_audit_failed.flag").write_text(error, encoding="utf-8")
        try:
            process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            error = error or "MATLAB exit timeout after input readback"
            owned = psutil.Process(process.pid)
            for row in owned.children(recursive=True):
                try:
                    row.kill()
                except psutil.NoSuchProcess:
                    pass
            process.kill()
            process.wait(timeout=15)
    good = error is None and process.returncode == 0 and len(final) == 2 and repro_matched == 96
    write_new(RESULT, dict(
        utc=utc(), release=authority, manifest_sources=sources, stages=final,
        retained_prior_v1_matlab_teardown_crash=source(PRIOR_V1_RECEIPT),
        reproducibility_bin_sha256_matched_vs_v1=repro_matched,
        matlab=source(native_log) if native_log.is_file() else None, stdout=source(stdout),
        actual_exit_code=process.returncode, verified_independent_inputs=good,
        audit_error=error, control_outcomes_generated=0, G4_pass=False,
    ))
    guard()
    print("H22_VS_EXOGENOUS_NATIVE_EXPORT_V6DP2B", good, process.returncode, repro_matched, RESULT, flush=True)
    if not good:
        raise SystemExit(f"Independent MATLAB export failed: rc={process.returncode}, err={error}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tag", required=True)
    run(p.parse_args().tag)
