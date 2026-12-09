"""Refine the failed zero-q witness and preserve its original energy readings."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_native_queue_runner_two_speed_v1 import check_sources, previous_attempt, source, write_new
from h22_initial_protocol_v1 import edit
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_S_dynamic_loss_experiment_v3 import PLAN as ORIGINAL
from h22_S_loss_interval_evidence_v1 import signed_loss_case
from h22_fullsuite_new_location_v1 import NEW


PLAN=NEW/"S_release/h22_S_zero_q_refinement_manifest_v1.json"
OUT=NEW/"S_release/h22_S_zero_q_refinement_result_v1.json"
TAG="h22a_zero_q_T20_Dn2_Rp200_M2_A1600_20261120"
ORIG_LABEL="h22a_full_loss_grid_T20_Dn2_Qp0_Rp200_M1_A800"
RUNNER=HERE/"h22_S_loss_interval_runner_v1.py"


def prepare():
    guard()
    plan=read(ORIGINAL)
    check_sources(plan["source_manifest"])
    original=next(j for j in plan["jobs"] if j["label"]==ORIG_LABEL)
    assert previous_attempt(original)[0]=="COMPLETED"
    outcome=signed_loss_case(Path(original["native_result"]),Path(original["watchdog_result"]))
    assert not outcome["finite_case_numeric_pass"] and not outcome["gates"]["field_balance"]
    assert all(v for k,v in outcome["gates"].items() if k!="field_balance")
    r=edit(HERE/"h22_S_loss_grid_runner_v1.py",RUNNER,
           [("from h22_S_loss_grid_evidence_v1 import","from h22_S_loss_interval_evidence_v1 import")])
    params=read(original["params"]["path"])
    config=NEW/"model_jobs"/f"{TAG}.json"
    write_new(config,dict(params,label=TAG,dt_s=.000125,steel_mm=3,gap_mm=.33,
                           purpose="Refine measured original zero q coordinate with unchanged power closure requirement"))
    job=dict(original,label=TAG,group=TAG,params=source(config),mesh_level=2,
        native_result=str(NEW/"models"/TAG/"worker_result.json"),
        watchdog_result=str(NEW/"control"/TAG/"watchdog_result.json"))
    write_new(PLAN,dict(plan,utc=utc(),jobs=[job],groups={TAG:1},
        source_manifest=plan["source_manifest"]+[r,source(ORIGINAL),source(Path(__file__)),source(HERE/"h22_S_loss_interval_evidence_v1.py")],
        original_rejected=outcome,actual_original_job=original,independent_q0_work_definition="Mean of sum i_mid times actual stored delta lambda",
        original_field_relative_criterion=.05,G4_pass=False))
    print("H22_ZERO_Q_REFINEMENT_PREPARED",outcome["interval_field_residual_W"],PLAN,flush=True)


def run(tag):
    from h22_S_loss_interval_runner_v1 import run as native_run
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    p=read(PLAN)
    check_sources(p["source_manifest"])
    job,=p["jobs"]
    try:
        state=previous_attempt(job)[0]
        if state=="PENDING":
            native_run(PLAN,tag,[job["group"]],workers=1,max_new=1)
    except SystemExit:
        if previous_attempt(job)[0]!="COMPLETED":
            raise
    assert previous_attempt(job)[0]=="COMPLETED"
    r=signed_loss_case(Path(job["native_result"]),Path(job["watchdog_result"]))
    saved=check_saved_decimal(job)
    passed=r["finite_case_numeric_pass"] and r["H_snapshot_bound"]["coverage_pass"]
    write_new(OUT,dict(utc=utc(),manifest=source(PLAN),old_rejected_record=p["original_rejected"],
        new_refined_record=r,setup_readback=saved,zero_q_witness_numerically_passed=passed,G4_pass=False))
    guard()
    print("H22_ZERO_Q_REFINEMENT_FINISHED",passed,r["interval_field_residual_W"],OUT,flush=True)
    if not passed:
        raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--prepare",action="store_true")
    group.add_argument("--tag")
    a=p.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
