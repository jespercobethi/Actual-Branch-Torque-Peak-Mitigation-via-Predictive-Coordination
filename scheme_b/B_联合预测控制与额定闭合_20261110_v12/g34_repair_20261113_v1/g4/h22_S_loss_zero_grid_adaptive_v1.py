"""Measure every original zero-q node with strictly audited adaptive precision."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot,available_to_start,check_sources,live_resources,previous_attempt,source,write_new,
)
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_fullsuite_new_location_v1 import NEW
from h22_S_dynamic_loss_experiment_v3 import PLAN as ORIGINAL,slot_key
from h22_S_loss_zero_precision_v1 import PLAN as PRECISION,RESULT as PRECISION_RESULT
from h22_S_loss_zero_precision_resume_v1 import PLAN as RESUMED,RESULT as RESUMED_RESULT
from h22_S_loss_zero_precision_progress_v1 import PLAN as PROGRESS_PLAN,RESULT as PROGRESS_RESULT
from h22_S_loss_progress_bound_v1 import progress_workers
from h22_S_loss_zero_q_repair_v1 import PLAN as PILOT,OUT as PILOT_RESULT,ORIG_LABEL
from h22_S_loss_precision_runner_v1 import audit_completed_job,run as native_run


PLAN=NEW/"S_release/h22_S_zero_q_grid_adaptive_manifest_v1.json"
OUT=NEW/"S_release/h22_S_zero_q_grid_adaptive_result_v1.json"
PROGRESS=NEW/"logs/S_loss_zero_q_grid_adaptive_live.json"


def prepare():
    guard()
    anchor_plan,anchor_result=next((p,r) for p,r in ((PROGRESS_PLAN,PROGRESS_RESULT),
        (RESUMED,RESUMED_RESULT),(PRECISION,PRECISION_RESULT)) if r.exists())
    original,precise,reference=map(read,(ORIGINAL,anchor_plan,anchor_result))
    assert reference["manifest"]==source(anchor_plan)
    check_sources(original["source_manifest"]+precise["source_manifest"])
    m3,=precise["jobs"]
    assert previous_attempt(m3)[0]=="COMPLETED"
    solve_ref,watchdog_ref=progress_workers()
    other=[job for job in original["jobs"] if job["phase"]=="grid" and
           read(job["params"]["path"])["points"][0]["iq_A"]==0 and job["label"]!=ORIG_LABEL]
    assert len(other)==15 and all(previous_attempt(j)[0]=="PENDING" for j in other)
    options=[]
    jobs=[m3]
    for prior in other:
        p=read(prior["params"]["path"])
        base=prior["label"].split("_M1_A800")[0]
        row=[]
        for l,steps,steel,gap in ((2,1600,3,.33),(3,3200,2,.2)):
            label=f"{base}_M{l}_A{steps}_audited_zero_q"
            path=NEW/"model_jobs"/f"{label}.json"
            write_new(path,dict(p,label=label,steel_mm=steel,gap_mm=gap,dt_s=p["dt_s"]*(800/steps),
                purpose="Resolution refinement at the exact registered signed-loss grid coordinate"))
            task=dict(prior,label=label,group=label,mesh_level=l,params=source(path),watchdog=watchdog_ref,
                native_result=str(NEW/"models"/label/"worker_result.json"),
                watchdog_result=str(NEW/"control"/label/"watchdog_result.json"))
            assert previous_attempt(task)[0]=="PENDING"
            row.append(task)
        options.append(dict(original=prior,attempts=row))
        jobs+=row
    first=next(j for j in original["jobs"] if j["label"]==ORIG_LABEL)
    options.insert(0,dict(original=first,attempts=[m3]))
    assert len(jobs)==31 and len(options)==16
    write_new(PLAN,dict(original,utc=utc(),jobs=jobs,groups={j["group"]:1 for j in jobs},coordinate_attempts=options,
        source_manifest=original["source_manifest"]+precise["source_manifest"]+[
            source(x) for x in (Path(__file__),ORIGINAL,anchor_plan,anchor_result,PILOT,PILOT_RESULT)]+[solve_ref,watchdog_ref],
        original_power_relative_limit=.05,visits_all_zero_q_coordinates_even_if_one_case_fails=True,
        complete_validation_only_if_every_native_node_passes=True,G4_pass=False))
    guard()
    print("H22_ZERO_Q_ALL_16_PREPARED_ADAPTIVE_M2_M3",PLAN,flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    p=read(PLAN)
    check_sources(p["source_manifest"])
    baseline=live_resources()
    results=[]
    accepted=0
    for row in p["coordinate_attempts"]:
        prerequisite=read(row["original"]["params"]["path"])
        coordinate=slot_key(dict(prerequisite["points"][0],temperature_C=prerequisite["temperature_C"]))
        evidence=[]
        selected=None
        for j in row["attempts"]:
            label=j["label"]
            progress=dict(utc=utc(),completed_cases=len(results),accepted_cases=accepted,planned_cases=16,active_label=label)
            atomic_snapshot(PROGRESS,dict(progress,status="running"))
            try:
                current=previous_attempt(j)[0]
                if current=="PENDING":
                    why,_=available_to_start(live_resources(),baseline,[])
                    if why:
                        raise RuntimeError(why)
                    try:
                        native_run(PLAN,tag+"_"+label,[j["group"]],workers=1,max_new=1)
                    except SystemExit:
                        if previous_attempt(j)[0]!="COMPLETED":
                            raise
                assert previous_attempt(j)[0]=="COMPLETED",label
                readback=audit_completed_job(j)
                saved=check_saved_decimal(j)
                native=readback["loss"]
                assert slot_key(native)==coordinate
                evidence.append(dict(job=j,case=native,saved=saved,passed=readback["passed"]))
                if readback["passed"]:
                    selected=j
                    accepted+=1
                    break
            except (Exception,SystemExit) as failure:
                atomic_snapshot(PROGRESS,dict(progress,status="stopped_with_evidence_preserved",
                    blocked_at=label,error=repr(failure)))
                raise
        results.append(dict(coordinate=coordinate,selected=selected,attempts=evidence))
    assert len(results)==len({tuple(r["coordinate"]) for r in results})==16
    write_new(OUT,dict(utc=utc(),manifest=source(PLAN),exact_accepted_coordinates=accepted,
        completed_cases=16,coordinate_evidence=results,all_zero_q_gates_pass=accepted==16,G4_pass=False))
    atomic_snapshot(PROGRESS,dict(utc=utc(),status="complete" if accepted==16 else "completed_with_gate_failures",
        completed_cases=16,accepted_cases=accepted,planned_cases=16,receipt=source(OUT)))
    guard()
    print("H22_ZERO_Q_ADAPTIVE_NATIVE_RESULT",accepted,OUT,flush=True)
    if accepted!=16:
        raise SystemExit(1)


if __name__=="__main__":
    a=argparse.ArgumentParser()
    m=a.add_mutually_exclusive_group(required=True)
    m.add_argument("--prepare",action="store_true")
    m.add_argument("--tag")
    p=a.parse_args()
    if p.prepare:
        prepare()
    else:
        run(p.tag)
