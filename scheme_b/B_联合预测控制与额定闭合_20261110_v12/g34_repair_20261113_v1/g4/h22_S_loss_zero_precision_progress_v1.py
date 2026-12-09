"""Repeat the exact unfinished precision witness with a progress-based limit."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_two_speed_v1 import check_sources,previous_attempt,source,write_new
from h22_fullsuite_new_location_v1 import NEW
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_zero_precision_resume_v1 import PLAN as UNSUCCESSFUL_COPY
from h22_S_loss_zero_precision_v1 import PLAN as ORIGINAL
from h22_S_loss_zero_q_repair_v1 import OUT as LAST_REFINEMENT
from h22_S_loss_progress_bound_v1 import progress_workers
from h22_S_loss_precision_interval_v1 import signed_loss_case
from h22_S_loss_precision_runner_v1 import run as native_run


PLAN=NEW/"S_release/h22_S_zero_q_precision_progress_manifest_v1.json"
RESULT=NEW/"S_release/h22_S_zero_q_precision_progress_result_v1.json"


def prepare():
    guard()
    p,copy=map(read,(ORIGINAL,UNSUCCESSFUL_COPY))
    check_sources(p["source_manifest"]+copy["source_manifest"])
    old,=p["jobs"]
    failure,=copy["jobs"]
    base=read(old["native_result"])
    trial=read(failure["native_result"])
    assert base["status"]==trial["status"]=="FAILED_OR_PARTIAL_LOSS_CASE"
    assert "exceeds 4200 seconds" in base["error"]
    assert "len(clock)==len(values)==count" in trial["traceback"]
    assert previous_attempt(failure)[0]=="FAILED_PRIOR_WATCHDOG"
    raw=read(old["params"]["path"])
    label=old["label"]+"_progress"
    f=NEW/"model_jobs"/f"{label}.json"
    write_new(f,dict(raw,label=label,purpose="Unchanged M3 A3200 physics, monitor actual solver progress rather than wall duration"))
    w,v=progress_workers()
    j=dict(old,label=label,group=label,params=source(f),watchdog=v,
           native_result=str(NEW/"models"/label/"worker_result.json"),
           watchdog_result=str(NEW/"control"/label/"watchdog_result.json"))
    write_new(PLAN,dict(p,utc=utc(),jobs=[j],groups={label:1},
        source_manifest=p["source_manifest"]+copy["source_manifest"]+[source(x) for x in
            (ORIGINAL,UNSUCCESSFUL_COPY,Path(__file__),HERE/"h22_S_loss_progress_bound_v1.py",old["native_result"],
             failure["native_result"],failure["watchdog_result"])]+[w,v],
        parent_clean_stop=source(old["native_result"]),failed_native_copy_continue=source(failure["native_result"]),
        unchanged_model_and_criterion=True,dead_end_no_partial_samples_counted=True,G4_pass=False))
    guard()
    print("H22_SAME_M3_PRECISION_RETRY_PROGRESS_MONITOR_PREPARED",PLAN,flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    p=read(PLAN)
    check_sources(p["source_manifest"])
    j,=p["jobs"]
    if previous_attempt(j)[0]=="PENDING":
        try:
            native_run(PLAN,tag,[j["group"]],workers=1,max_new=1)
        except SystemExit:
            if previous_attempt(j)[0]!="COMPLETED":
                raise
    assert previous_attempt(j)[0]=="COMPLETED"
    x=signed_loss_case(Path(j["native_result"]),Path(j["watchdog_result"]))
    q=check_saved_decimal(j)
    before=read(LAST_REFINEMENT)["new_refined_record"]
    good=x["finite_case_numeric_pass"] and x["H_snapshot_bound"]["coverage_pass"]
    write_new(RESULT,dict(utc=utc(),manifest=source(PLAN),precision_native_case=x,config=q,
        M2_to_M3_and_time_difference=difference(before,x),unchanged_power_gate_passed=good,
        zero_q_witness_numerically_passed=good,G4_pass=False))
    guard()
    print("H22_M3_REAL_NATIVE_RETRY_COMPLETE",good,x["interval_field_residual_W"],RESULT,flush=True)
    if not good:
        raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--prepare",action="store_true")
    m.add_argument("--tag")
    a=p.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
