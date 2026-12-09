"""Continue the clean-stopped 3200-step precision witness without erasing it."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_two_speed_v1 import check_sources,previous_attempt,source,write_new
from h22_initial_protocol_v1 import edit
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_fullsuite_new_location_v1 import NEW
from h22_S_loss_zero_precision_v1 import PLAN as ORIGINAL
from h22_S_loss_zero_q_repair_v1 import OUT as LAST_REFINEMENT
from h22_S_loss_precision_runner_v1 import run as native_run
from h22_S_loss_precision_interval_v1 import signed_loss_case


PLAN=NEW/"S_release/h22_S_zero_q_precision_resume_manifest_v1.json"
RESULT=NEW/"S_release/h22_S_zero_q_precision_resume_result_v1.json"
WORKER=HERE/"h22_S_loss_precision_resume_worker_v1.py"
WATCHDOG=HERE/"h22_S_loss_precision_resume_watchdog_v1.py"


def prepare():
    guard()
    origin=read(ORIGINAL)
    check_sources(origin["source_manifest"])
    old,=origin["jobs"]
    native,monitor=map(Path,(old["native_result"],old["watchdog_result"]))
    proof,receipt=map(read,(native,monitor))
    assert proof["status"]=="FAILED_OR_PARTIAL_LOSS_CASE"
    assert "precision solve exceeds 4200 seconds" in proof["error"]
    assert receipt["actual_exit_code"]!=0 and receipt["hard_timeout_or_memory_stop"] is None
    project=Path(proof["project"])
    folder=project.with_suffix(".aedtresults")
    profiles=[f for f in folder.rglob("*.profile") if f.is_file()]
    assert len(profiles)==1
    n=len(re.findall(r"Name='Time - [0-9.eE+-]+s'",profiles[0].read_text(encoding="utf-8-sig")))
    assert 2700<n<=3201,n
    ref=edit(HERE/"h22_S_loss_precision_watchdog_v1.py",WATCHDOG,[
        ("h22_S_loss_precision_worker_v1.py",WORKER.name),
    ])
    label=old["label"]+"_continue"
    raw=read(old["params"]["path"])
    f=NEW/"model_jobs"/f"{label}.json"
    write_new(f,dict(raw,label=label,clean_stop_parent_project=source(project),
        parent_worker_receipt=source(native),parent_watchdog_receipt=source(monitor),
        purpose="Resume native Clean Stop on an unmodified copy of its project and saved results"))
    job=dict(old,label=label,group=label,params=source(f),watchdog=ref,
        native_result=str(NEW/"models"/label/"worker_result.json"),
        watchdog_result=str(NEW/"control"/label/"watchdog_result.json"))
    write_new(PLAN,dict(origin,utc=utc(),jobs=[job],groups={label:1},
        source_manifest=origin["source_manifest"]+[source(x) for x in (ORIGINAL,native,monitor,project,profiles[0],
            WORKER,Path(__file__))]+[ref],parent_native_job=old,profile_step_group_count_before_resume=n,
        original_precision_criterion=.05,unchanged_space_and_time_step=True,G4_pass=False))
    print("H22_PREPARED_RESUME_FROM_NATIVE_CLEAN_STOP",n,PLAN,flush=True)


def run(tag):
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
    native=read(job["native_result"])
    retained=native["retained_prefix"]
    assert retained["total_final_samples"]==3201 and retained["identical_native_samples"]>2700
    r=signed_loss_case(Path(job["native_result"]),Path(job["watchdog_result"]))
    saved=check_saved_decimal(job)
    before=read(LAST_REFINEMENT)["new_refined_record"]
    passed=r["finite_case_numeric_pass"] and r["H_snapshot_bound"]["coverage_pass"]
    write_new(RESULT,dict(utc=utc(),manifest=source(PLAN),native_restart_saved_data=retained,
        precision_native_case=r,config=saved,M2_to_M3_and_time_difference=difference(before,r),
        zero_q_witness_numerically_passed=passed,unchanged_power_gate_passed=passed,G4_pass=False))
    guard()
    print("H22_CLEAN_STOP_CONTINUATION_COMPLETE",passed,r["interval_field_residual_W"],RESULT,flush=True)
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
