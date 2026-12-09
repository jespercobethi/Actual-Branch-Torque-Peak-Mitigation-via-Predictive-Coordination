"""Apply the recorded H22 E-drive allocation to the next spatial-refinement stage."""
import argparse
import os
from pathlib import Path
import re
import runpy
import sys

import h22_S_e_round_reserve_v1 as budget


def run(mode,tag):
    budget.guard()
    assert mode in ("--scouts-tag","--continuation-tag") and re.fullmatch("[A-Za-z0-9_]+",tag)
    allocation=budget.read(budget.AUTH)
    assert allocation["policy"]==budget.source(Path(budget.__file__))
    assert allocation["host_storage"]=="E:"
    assert allocation["round_incremental_budget_bytes"]==allocation["E_minimum_free_headroom_bytes"]==budget.ROUND_BYTES
    assert allocation["native_ram_C_pagefile_and_C_free_guards_retained"]
    budget.check_sources(allocation["guard_sources"])
    for name in ("TEMP","TMP"):
        assert Path(os.environ[name]).resolve().drive.upper()=="E:",name
    limit=allocation["measured_preserved_workspace_bytes"]+allocation["round_incremental_budget_bytes"]
    budget.continuation_policy(budget.guard_modules(),limit)
    target=Path(__file__).with_name("h22_S_zero_q_m5_refinement_v1.py")
    sys.argv=[str(target),mode,tag]
    print("H22_M5_USES_EXISTING_E_ROUND_ALLOCATION",budget.AUTH,flush=True)
    runpy.run_path(str(target),run_name="__main__")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--scouts-tag")
    group.add_argument("--continuation-tag")
    a=p.parse_args()
    run("--scouts-tag" if a.scouts_tag else "--continuation-tag",a.scouts_tag or a.continuation_tag)
