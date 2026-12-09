"""Run a higher-accuracy native check at the unresolved zero-q coordinate."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_two_speed_v1 import check_sources, previous_attempt, source, write_new
from h22_initial_protocol_v1 import edit
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_fullsuite_new_location_v1 import NEW
from h22_S_loss_zero_q_repair_v1 import PLAN as LAST_PLAN, OUT as LAST_RESULT


PLAN=NEW/"S_release/h22_S_zero_q_precision_manifest_v1.json"
RESULT=NEW/"S_release/h22_S_zero_q_precision_result_v1.json"
LABEL="h22a_zero_q_T20_Dn2_Rp200_M3_A3200_20261120"
WORKER="h22_S_loss_precision_worker_v1.py"
WATCHDOG="h22_S_loss_precision_watchdog_v1.py"


def prepare():
    guard()
    prior=read(LAST_PLAN)
    evidence=read(LAST_RESULT)
    assert evidence["manifest"]==source(LAST_PLAN) and not evidence["zero_q_witness_numerically_passed"]
    check_sources(prior["source_manifest"])
    job,=prior["jobs"]
    assert previous_attempt(job)[0]=="COMPLETED"
    w=edit(HERE/"h22_S_loss_grid_worker_v1.py",HERE/WORKER,[
        ("round(stop/dt) in (800,1600)", "round(stop/dt) in (800,1600,3200)"),
        ("if time.monotonic()-started>2400:", "if time.monotonic()-started>4200:"),
        ("Ownedsigned500 native2400s", "Owned H22 M3 precision solve exceeds 4200 seconds"),
    ])
    v=edit(HERE/"h22_S_loss_grid_watchdog_v1.py",HERE/WATCHDOG,[
        ("h22_S_loss_grid_worker_v1.py",WORKER),
        ("now-started>3300:reason='LOSS_TOTAL_HARD_TIMEOUT_3300S'",
         "now-started>4800:reason='LOSS_TOTAL_HARD_TIMEOUT_4800S'"),
    ])
    e=edit(HERE/"h22_S_loss_grid_evidence_v1.py",HERE/"h22_S_loss_precision_raw_v1.py",[
        ("round(stop/dt) in (800,1600)", "round(stop/dt) in (800,1600,3200)"),
    ])
    i=edit(HERE/"h22_S_loss_interval_evidence_v1.py",HERE/"h22_S_loss_precision_interval_v1.py",[
        ("from h22_S_loss_grid_evidence_v1 import","from h22_S_loss_precision_raw_v1 import"),
    ])
    q=edit(HERE/"h22_S_loss_interval_runner_v1.py",HERE/"h22_S_loss_precision_runner_v1.py",[
        ("from h22_S_loss_interval_evidence_v1 import","from h22_S_loss_precision_interval_v1 import"),
    ])
    raw=read(job["params"]["path"])
    assert raw["dt_s"]==.000125
    p=NEW/"model_jobs"/f"{LABEL}.json"
    write_new(p,dict(raw,label=LABEL,dt_s=.0000625,steel_mm=2,gap_mm=.20,
        purpose="Prespecified precision diagnosis on the failed zero-q coordinate"))
    item=dict(job,label=LABEL,group=LABEL,params=source(p),mesh_level=3,watchdog=v,
        native_result=str(NEW/"models"/LABEL/"worker_result.json"),
        watchdog_result=str(NEW/"control"/LABEL/"watchdog_result.json"))
    write_new(PLAN,dict(prior,utc=utc(),jobs=[item],groups={LABEL:1},
        source_manifest=prior["source_manifest"]+[source(LAST_PLAN),source(LAST_RESULT),source(Path(__file__)),w,v,e,i,q],
        previous_refinement=source(LAST_RESULT),unchanged_power_gate=.05,single_native_core=True,
        larger_timeout_only_for_explicit_3200_step_trial=True,G4_pass=False))
    guard()
    print("H22_ZERO_Q_M3_A3200_PRECISION_PROBE_PREPARED",PLAN,flush=True)


def run(tag):
    from h22_S_loss_precision_runner_v1 import run as native_run
    from h22_S_loss_precision_interval_v1 import signed_loss_case
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+",tag)
    p=read(PLAN)
    check_sources(p["source_manifest"])
    job,=p["jobs"]
    try:
        if previous_attempt(job)[0]=="PENDING":
            native_run(PLAN,tag,[job["group"]],workers=1,max_new=1)
    except SystemExit:
        if previous_attempt(job)[0]!="COMPLETED":
            raise
    assert previous_attempt(job)[0]=="COMPLETED"
    result=signed_loss_case(Path(job["native_result"]),Path(job["watchdog_result"]))
    saved=check_saved_decimal(job)
    before=read(LAST_RESULT)["new_refined_record"]
    passed=result["finite_case_numeric_pass"] and result["H_snapshot_bound"]["coverage_pass"]
    write_new(RESULT,dict(utc=utc(),manifest=source(PLAN),earlier_refinement=p["previous_refinement"],
        precision_native_case=result,config=saved,M2_to_M3_and_time_difference=difference(before,result),
        unchanged_power_gate_passed=passed,zero_q_witness_numerically_passed=passed,G4_pass=False))
    guard()
    print("H22_ZERO_Q_M3_A3200_RESULT",passed,result["interval_field_residual_W"],RESULT,flush=True)
    if not passed:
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
