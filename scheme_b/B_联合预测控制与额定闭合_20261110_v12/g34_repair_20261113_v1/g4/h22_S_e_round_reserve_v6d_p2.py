"""Versioned E-drive incremental budget policy for H22 V6d-Full-10A + v6d_p2 closed-loop suite."""
import argparse
import importlib
import inspect
import os
from pathlib import Path
import runpy
import shutil
import sys

HERE = Path(__file__).resolve().parent
D34 = HERE.parent
sys.path[:0] = [str(HERE), str(D34 / "g4_cpp"), str(D34)]

from g34_common import W34, guard, read, utc
from g4_native_queue_runner_two_speed_v1 import GIB, check_sources, source, write_new
from h22_fullsuite_new_location_v1 import NEW


AUTH = NEW / "S_release/h22_S_e_round_storage_20261226_v6d_p2.json"
V6D_AUTH = NEW / "S_release/h22_S_e_round_storage_20261222_v6d.json"
V6D_VALIDATION = NEW / "S_release/h22_S_loss_grid_validation_v6d.json"
V1_OBSERVED_FAILURE = NEW / "S_release/S004_S011_development_v1/observed_development_results.json"
CONTACT_V3_PROOF = NEW / "S_release/contact_port_v3/contact_software_only_proof_v3.json"
ROUND_BYTES = 40 * GIB
MIN_FREE_BYTES = 30 * GIB
GUARDS = (
    "g4_native_queue_runner_v3",
    "g4_native_queue_runner_two_speed_v1",
    "h22_S_loss_precision_runner_v1",
    "h22_S_loss_precision_runner_v2",
)
ENTRIES = (
    "g4/h22_S_conditional_duty_v6d.py",
    "g4_cpp/h22_S_observed_development_v6d_p2.py",
    "g4_cpp/h22_S_dc_campaign_v6d_p2.py",
    "g4_cpp/h22_S_export_vs_v6d_p2.py",
    "g4_cpp/h22_S_vs_campaign_v6d_p2.py",
)


def guard_modules():
    return [importlib.import_module(name) for name in GUARDS]


def declare():
    guard()
    assert W34.resolve().drive.upper() == "E:" and NEW.resolve().is_relative_to(W34.resolve())
    before = sum(f.stat().st_size for f in W34.rglob("*") if f.is_file())
    e_free = shutil.disk_usage("E:/").free
    assert e_free >= ROUND_BYTES + MIN_FREE_BYTES, (e_free / GIB, (ROUND_BYTES + MIN_FREE_BYTES) / GIB)
    v6d_val = read(V6D_VALIDATION)
    assert v6d_val["conditional_dynamic_loss_accepted"] is True and v6d_val["passed_blind_count"] == 8
    write_new(AUTH, dict(
        utc=utc(),
        policy=source(Path(__file__)),
        host_storage="E:",
        preceding_v6d_storage_allocation=source(V6D_AUTH),
        accepted_v6d_loss_validation_receipt=source(V6D_VALIDATION),
        preserved_v1_observed_failure_receipt=source(V1_OBSERVED_FAILURE),
        contact_port_v3_proof=source(CONTACT_V3_PROOF),
        phase_averaged_nominal_tangent=True,
        measured_preserved_workspace_bytes=before,
        round_incremental_budget_bytes=ROUND_BYTES,
        E_free_bytes_at_admission=e_free,
        E_minimum_free_headroom_bytes=MIN_FREE_BYTES,
        original_evidence_and_native_jobs_retained=True,
        only_h22_remaining_stages_admitted=list(ENTRIES),
        native_ram_C_pagefile_and_C_free_guards_retained=True,
        guard_sources=[source(Path(m.__file__)) for m in guard_modules()],
    ))
    print("H22_E_ALLOCATION_V6DP2", before / GIB, e_free / GIB, AUTH, flush=True)


def continuation_policy(modules, budget):
    for m in modules:
        body = inspect.getsource(m.available_to_start)
        old = "if total + GIB > 30 * GIB:"
        assert body.count(old) == 1
        assert body.count("G34_ESTIMATED_WORKSPACE_CAP_30_GIB") == 1
        for condition in (
            "PHYSICAL_RAM_HEADROOM_BELOW_3_GIB",
            "E_FREE_SPACE_BELOW_30_GIB",
            "C_FREE_SPACE_DROPPED_BY_MORE_THAN_1_GIB",
            "C_PAGEFILE_GREW_SINCE_QUEUE_PREFLIGHT",
            "NON_QUEUE_MATLAB_OR_AEDT_PRESENT",
        ):
            assert condition in body
        code = body.replace(old, "if total + GIB > H22_MEASURED_ROUND_TOTAL_BYTES:")
        code = code.replace("G34_ESTIMATED_WORKSPACE_CAP_30_GIB", "H22_E_INCREMENTAL_ROUND_BUDGET_V6DP2_REACHED")
        ns = dict(m.__dict__, H22_MEASURED_ROUND_TOTAL_BYTES=budget)
        exec(compile(code, str(Path(m.__file__)) + " [H22 E-only continuation v6d_p2]", "exec"), ns)
        m.available_to_start = ns["available_to_start"]


def resume(entry, args):
    guard()
    assert entry in ENTRIES
    p = read(AUTH)
    assert p["policy"] == source(Path(__file__)) and p["host_storage"] == "E:"
    assert p["round_incremental_budget_bytes"] == ROUND_BYTES
    assert p["E_minimum_free_headroom_bytes"] == MIN_FREE_BYTES
    assert p["only_h22_remaining_stages_admitted"] == list(ENTRIES)
    assert p["native_ram_C_pagefile_and_C_free_guards_retained"]
    check_sources(p["guard_sources"])
    for path in ("TEMP", "TMP"):
        assert Path(os.environ[path]).resolve().drive.upper() == "E:", path
    limit = p["measured_preserved_workspace_bytes"] + p["round_incremental_budget_bytes"]
    continuation_policy(guard_modules(), limit)
    target = D34 / entry
    assert target.resolve().is_relative_to(D34.resolve())
    sys.argv = [str(target), *args]
    print("H22_E_CONTINUATION_V6DP2_SCOPE", entry, AUTH, flush=True)
    runpy.run_path(str(target), run_name="__main__")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    mode = a.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--entry", choices=ENTRIES)
    a.add_argument("args", nargs=argparse.REMAINDER)
    ns = a.parse_args()
    if ns.prepare:
        declare()
    else:
        extra = ns.args[1:] if ns.args[:1] == ["--"] else ns.args
        resume(ns.entry, extra)
