"""Advance registered nonzero-current coordinates while resolving near-zero field work."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot, available_to_start, check_sources, live_resources, previous_attempt, source, write_new,
)
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_dynamic_loss_experiment_v3 import PLAN as ORIGINAL
from h22_S_loss_interval_runner_v1 import audit_completed_job, run as native_run
from h22_S_loss_zero_q_repair_v1 import OUT as ZERO_RESULT, RUNNER
from h22_fullsuite_new_location_v1 import NEW


PLAN=NEW/"S_release/h22_S_nonzero_loss_continuation_manifest_v1.json"
OUT=NEW/"S_release/h22_S_nonzero_loss_continuation_result_v1.json"
PROGRESS=NEW/"logs/S_loss_nonzero_continuation_live.json"


def prepare():
    guard()
    p=read(ORIGINAL)
    check_sources(p["source_manifest"])
    base=read(ZERO_RESULT)
    assert not base["zero_q_witness_numerically_passed"]
    groups=[j for j in p["jobs"] if j["phase"] in ("grid","refine") and
            read(j["params"]["path"])["points"][0]["iq_A"]!=0]
    assert len(groups)==36
    write_new(PLAN,dict(p,utc=utc(),jobs=groups,groups={j["group"]:1 for j in groups},
        source_manifest=p["source_manifest"]+[source(ORIGINAL),source(ZERO_RESULT),source(RUNNER),
            source(HERE/"h22_S_loss_interval_evidence_v1.py"),source(Path(__file__))],
        finite_nonzero_training_and_refinement_only=True,remaining_zero_q_tests_required=True,G4_pass=False))
    print("H22_KEEP_NONZERO_GRID_MOVING_WITH_ZERO_Q_GATE_STILL_OPEN",PLAN,flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    plan=read(PLAN)
    check_sources(plan["source_manifest"])
    baseline=live_resources()
    receipt=[]
    for job in plan["jobs"]:
        label=job["label"]
        status=previous_attempt(job)[0]
        common=dict(utc=utc(),completed_cases=len(receipt),planned_cases=36,active_label=label)
        atomic_snapshot(PROGRESS,dict(common,status="running"))
        try:
            if status=="PENDING":
                why,_=available_to_start(live_resources(),baseline,[])
                if why:
                    raise RuntimeError(why)
                native_run(PLAN,tag+"_"+label,[job["group"]],workers=1,max_new=1)
            assert previous_attempt(job)[0]=="COMPLETED"
            a=audit_completed_job(job)
            s=check_saved_decimal(job)
            assert a["passed"],label
            receipt.append(dict(case=a["loss"],saved=s))
        except (Exception,SystemExit) as err:
            atomic_snapshot(PROGRESS,dict(common, status="stopped_with_evidence_preserved",
                blocked_at=label,error=repr(err)))
            raise
    assert len(receipt)==36
    write_new(OUT,dict(utc=utc(),plan=source(PLAN),completed_nonzero_cases=36,new_evidence=receipt,
                      zero_q_complete=False,field_map_release=False,G4_pass=False))
    atomic_snapshot(PROGRESS,dict(utc=utc(),status="complete",completed_cases=36,planned_cases=36,receipt=source(OUT)))
    guard()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--tag")
    a=p.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
