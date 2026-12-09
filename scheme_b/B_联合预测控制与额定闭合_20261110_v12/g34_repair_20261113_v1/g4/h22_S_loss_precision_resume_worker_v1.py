"""Reopen the clean-stopped precision project on a separate copy and continue it."""
import argparse
from pathlib import Path
import shutil
import sys
import time
import traceback

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import ROOT, event, guard, read, sha, utc, write
from g4_native import setup_aedt
from g4_native_queue_runner_two_speed_v1 import check_sources, source
from h22_fullsuite_new_location_v1 import NEW
from h22_S_loss_precision_worker_v1 import finite_saved_H, postprocess


SETUP="G4Signed500"
ANCHOR_QUANTITIES=("Moving1.Position","Moving1.Torque","FluxLinkage(PhaseA)")


def wave(app,name):
    sol=app.post.get_solution_data(expressions=name,setup_sweep_name=f"{SETUP} : Transient",
        report_category="Transient",primary_sweep_variable="Time",domain="Sweep")
    if not sol:
        raise RuntimeError(f"Clean-stop prefix is unavailable for {name}")
    clock, values=sol.get_expression_data(name,convert_to_SI=True)
    return np.ravel(clock),np.ravel(values)


def run(job):
    guard()
    label=job["label"]
    root=(NEW/"models").resolve()
    folder=(root/label).resolve()
    assert folder.parent==root and not folder.exists()
    parent=job["clean_stop_parent_project"]
    old=Path(parent["path"]).resolve()
    assert old.parent.parent==root and old.suffix==".aedt" and old.parent!=folder
    assert old.with_suffix(".aedtresults").is_dir()
    check_sources([parent,job["parent_worker_receipt"],job["parent_watchdog_receipt"]])
    folder.mkdir()
    project=folder/old.name
    report=dict(utc=utc(),job=job,project=str(project),points=[],status="RUNNING",G4_pass=False)
    app=None

    def stage(name,**details):
        report.update(stage=name,heartbeat=report.get("heartbeat",0)+1)
        write(folder/"worker_progress.json",report)
        event(label,name,**details)

    try:
        stage("BUILD_START")
        shutil.copy2(old,project)
        assert sha(project)==parent["sha256"]
        shutil.copytree(old.with_suffix(".aedtresults"),project.with_suffix(".aedtresults"))
        app=setup_aedt()(project=str(project),design="G2Sector",solution_type="TransientXY",
                        version="2024.2",non_graphical=True,new_desktop=True)
        assert SETUP in app.setup_names and app.symmetry_multiplier==6
        assert {'Stator','RotorSteel','G4_MotionBand'}.issubset(app.modeler.object_names)
        dt=job["dt_s"]
        p,=job["points"]
        rpm=p["rpm"]
        stop=.08*500/abs(rpm)
        count=round(stop/dt)+1
        assert count==3201 and dt==.0000625
        stage("CLEAN_STOP_PREFIX_READBACK")
        prefix={key:wave(app,key) for key in ANCHOR_QUANTITIES}
        n=len(prefix[ANCHOR_QUANTITIES[0]][0])
        assert 2700<n<=count,n
        for clock,values in prefix.values():
            assert len(clock)==len(values)==n and np.isfinite(values).all()
            np.testing.assert_allclose(clock,np.arange(n)*dt,rtol=0,atol=1e-10)
        stage("BEFORE_NATIVE_ANALYZE",existing_samples=n,total_samples=count)
        start=time.monotonic()
        if n<count:
            assert app.analyze_setup(SETUP,cores=1,tasks=1,blocking=False)
            time.sleep(2)
            while app.desktop_class.are_there_simulations_running:
                stage("NATIVE_SOLVING",elapsed_s=time.monotonic()-start,retained_prefix=n)
                time.sleep(10)
        stage("EXPORT_NATIVE_AXES")
        for name,(x,y) in prefix.items():
            clock,values=wave(app,name)
            assert len(clock)==len(values)==count
            assert np.array_equal(clock[:n],x) and np.array_equal(values[:n],y),name
        axis=read(ROOT/"g2_em_repair_20261113_v1/frozen_dq_axis_AH.json")["axis_d"]
        T=job["temperature_C"]
        value=postprocess(app,SETUP,folder,axis,rpm,p["id_A"],p["iq_A"],T,dt,stop)
        stage("PM_H_SAVED_SNAPSHOTS")
        value["saved_snapshot_H_sufficient_bound"]=finite_saved_H(app,SETUP,folder,T,dt,stop)
        value.update(tilt_deg=job["tilt_deg"],native_project=str(project),dt_s=dt,stop_s=stop,
                     mesh=dict(steel_mm=job["steel_mm"],gap_mm=job["gap_mm"]))
        report["points"]=[value]
        report["retained_prefix"]=dict(identical_native_samples=n, total_final_samples=count,
            verified_quantities=list(ANCHOR_QUANTITIES),parent=parent,appended_samples=count-n,
            executed_against_existing_native_solution=True,continuation_elapsed_s=time.monotonic()-start)
        stage("SAVE_PROJECT")
        app.save_project()
        stage("CLOSE_DESKTOP")
        app.release_desktop(close_projects=True,close_desktop=True)
        app=None
        assert source(old)==parent
        report.update(status="COMPLETE_SIGNED500_FINITE_LOSS_CASE",project_sha256=sha(project))
    except BaseException as err:
        report.update(status="FAILED_OR_PARTIAL_LOSS_CASE",error=str(err),traceback=traceback.format_exc())
        if app is not None:
            try:
                app.save_project()
            except Exception:
                pass
            app.release_desktop(close_projects=True,close_desktop=True)
    finally:
        write(folder/"worker_result.json",report)
    guard()
    if report["status"]!="COMPLETE_SIGNED500_FINITE_LOSS_CASE":
        raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--job",required=True,type=Path)
    run(read(p.parse_args().job))
