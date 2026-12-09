"""Refine only zero-q nodes that still fail after the M2/M3 trials."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_two_speed_v1 import (
    atomic_snapshot, available_to_start, check_sources, live_resources, previous_attempt, source, write_new,
)
from h22_fullsuite_new_location_v1 import NEW
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_loss_precision_runner_v1 import audit_completed_job, run as native_run
from h22_S_loss_progress_bound_v1 import progress_workers
from h22_S_loss_zero_grid_adaptive_v1 import PLAN as PREVIOUS, OUT as PREVIOUS_RESULT
from h22_S_dynamic_loss_experiment_v3 import slot_key


PLAN=NEW/"S_release/h22_S_zero_q_spatial_refinement_manifest_v1.json"
OUT=NEW/"S_release/h22_S_zero_q_spatial_refinement_result_v1.json"
PROGRESS=NEW/"logs/S_loss_zero_q_spatial_refinement_live.json"


def prepare():
    guard()
    prior, outcome=map(read,(PREVIOUS,PREVIOUS_RESULT))
    assert outcome["manifest"]==source(PREVIOUS) and outcome["completed_cases"]==16
    assert not outcome["all_zero_q_gates_pass"]
    check_sources(prior["source_manifest"])
    w,v=progress_workers()
    jobs=[]
    for row in outcome["coordinate_evidence"]:
        if row["selected"] is not None:
            continue
        attempt=row["attempts"][-1]
        old=attempt["job"]
        p=read(old["params"]["path"])
        assert old["mesh_level"]==3 and p["steel_mm"]==2 and p["gap_mm"]==.2
        assert round((.08*500/abs(p["points"][0]["rpm"]))/p["dt_s"])==3200
        k=slot_key(attempt["case"])
        assert k==tuple(row["coordinate"])
        label=old["label"].split("_M3_")[0]+"_M4_A3200_zero_q"
        f=NEW/"model_jobs"/f"{label}.json"
        write_new(f,dict(p,label=label,steel_mm=1.55,gap_mm=.14,purpose="Refine airgap and steel at fixed prior M3 time discretization"))
        improved=dict(old,label=label,group=label,mesh_level=4,params=source(f),watchdog=v,
            native_result=str(NEW/"models"/label/"worker_result.json"),
            watchdog_result=str(NEW/"control"/label/"watchdog_result.json"))
        jobs.append(dict(at=k,earlier=attempt,job=improved))
    assert len(jobs)==16-outcome["exact_accepted_coordinates"]
    queue=[a["job"] for a in jobs]
    write_new(PLAN,dict(prior,utc=utc(),jobs=queue,groups={j["group"]:1 for j in queue},
        source_manifest=prior["source_manifest"]+[source(x) for x in (PREVIOUS,PREVIOUS_RESULT,Path(__file__))]+[w,v],
        original_adaptive_result=source(PREVIOUS_RESULT),precise_targets=jobs,
        residual_limit_unchanged=True,mesh_convergence_checked_separately=True,G4_pass=False))
    guard()
    print("H22_ZERO_Q_M4_SAME_DT_UNRESOLVED_TARGETS",len(jobs),PLAN,flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    p=read(PLAN)
    check_sources(p["source_manifest"])
    baseline=live_resources()
    parent=read(PREVIOUS_RESULT)
    recovered={}
    for item in p["precise_targets"]:
        j=item["job"]
        label=j["label"]
        status=dict(utc=utc(),planned_cases=len(p["jobs"]),completed_cases=len(recovered),active_label=label)
        atomic_snapshot(PROGRESS,dict(status,status="running"))
        try:
            if previous_attempt(j)[0]=="PENDING":
                why,_=available_to_start(live_resources(),baseline,[])
                if why:
                    raise RuntimeError(why)
                try:
                    native_run(PLAN,tag+"_"+label,[j["group"]],workers=1,max_new=1)
                except SystemExit:
                    if previous_attempt(j)[0]!="COMPLETED":
                        raise
            assert previous_attempt(j)[0]=="COMPLETED"
            native=audit_completed_job(j)
            saved=check_saved_decimal(j)
            old=item["earlier"]["case"]
            row=native["loss"]
            assert slot_key(row)==slot_key(old)==tuple(item["at"])
            assert row["time_step_s"]==old["time_step_s"]
            delta=difference(old,row)
            recovered[tuple(item["at"])]=dict(job=j,case=row,saved=saved,mesh_comparison=delta,
                passed=bool(native["passed"] and delta["converged"]))
        except (Exception,SystemExit) as err:
            atomic_snapshot(PROGRESS,dict(status,status="stopped_with_evidence_preserved",blocked_at=label,error=repr(err)))
            raise
    all_rows=[]
    for item in parent["coordinate_evidence"]:
        k=tuple(item["coordinate"])
        if k in recovered:
            measured=recovered[k]
            item=dict(item,attempts=item["attempts"]+[measured],selected=measured["job"] if measured["passed"] else None)
        all_rows.append(item)
    accepted=sum(item["selected"] is not None for item in all_rows)
    assert len(all_rows)==16
    write_new(OUT,dict(utc=utc(),manifest=source(PLAN),exact_accepted_coordinates=accepted,
                      original_adaptive_result=source(PREVIOUS_RESULT),completed_cases=16,
                      coordinate_evidence=all_rows,all_zero_q_gates_pass=accepted==16,G4_pass=False))
    atomic_snapshot(PROGRESS,dict(utc=utc(),status="complete" if accepted==16 else "completed_with_gate_failures",
        completed_cases=len(recovered),accepted_coordinate_count=accepted,planned_cases=len(p["jobs"]),result=source(OUT)))
    guard()
    print("H22_ZERO_Q_M4_RESULTS",accepted,OUT,flush=True)
    if accepted!=16:
        raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--tag")
    a=parser.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
