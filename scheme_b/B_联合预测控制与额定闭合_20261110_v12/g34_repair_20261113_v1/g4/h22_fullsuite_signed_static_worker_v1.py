"""Memory-bounded, one-project-per-block native G4 worker (at most8 points).

Must run under the external stage/RPC watchdog. No existing native project opens.
"""
import argparse
import gc
from pathlib import Path
import sys
import time
import traceback
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,E34,W34,read,write,sha,guard,event,utc
from g4_sector_motion_builder import make_motion
from g4_sector_sampling import parameterize_zero,extract
import math

def point_variations(app,id_A,iq_A,angle):
    assert math.hypot(id_A,iq_A)<=150 and -65<=id_A<=0 and abs(iq_A)<=140
    requested={'G4_Id':f'{id_A}A','G4_Iq':f'{iq_A}A','G4_Angle':f'{angle}deg'}
    for key,value in requested.items():app[key]=value
    return {key:[value] for key,value in requested.items()}
import g4_sector_sampling_singlecore_v1 as onecore
from g4_candidate_periodic_v1 import sufficient_H
HERE=Path(__file__).resolve().parent
APP=None


def main(job,report):
    global APP
    guard();label=job['label'];points=job['points']
    assert 1<=len(points)<=8 and label.replace('_','').isalnum()
    plan=read(HERE/'g4_independent_candidate_protocol_v3.json')
    motor=next(m for m in plan['motors'] if m['tilt_deg']==job['tilt_deg'])
    T=job['temperature_C'];assert T in [20,80,120]
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    folder=W34/'g4/h22_fullsuite_20261119ag/models'/label;folder.mkdir(parents=True,exist_ok=False)
    project=folder/(label+'.aedt')
    report.update(job=job,job_sha256=sha(job['_job_file']),project=str(project),points=[])
    def stage(name,**kw):
        report['stage']=name;report['stage_utc']=utc();write(folder/'worker_progress.json',report)
        event(label,name,**kw)
    onecore.event=lambda owner,name,**kw:event(label,name,**kw)
    stage('BUILD_START')
    started=time.monotonic();APP,geom,receipt=make_motion(project,motor['config'],T,axis)
    report['build_elapsed_s']=time.monotonic()-started
    report['owned_aedt_pid']=int(APP.desktop_class.aedt_process_id)
    report['bindings']=parameterize_zero(APP,axis,job.get('steel_mm',5),job.get('gap_mm',.5))
    write(folder/'definition.json',dict(config=motor['config'],derived=motor['derived'],receipt=receipt))
    first=None
    for index,point in enumerate(points):
        id_A,iq_A,angle=point['id_A'],point['iq_A'],point['angle_deg']
        variation=point_variations(APP,id_A,iq_A,angle);setup=f'G4_Block_{index:03d}'
        stage('BEFORE_NATIVE_ANALYZE',point_index=index,physical_point=point)
        elapsed=onecore.solve_one_step(APP,setup,folder,timeout_s=120)
        stage('NATIVE_FINISHED_EXPORT_START',point_index=index)
        row=extract(APP,setup,folder/setup,axis,variation,id_A,iq_A,angle)
        row.update(global_index=point.get('global_index'),tilt_deg=job['tilt_deg'],temperature_C=T,
                   design_id=motor['config']['design_id'],native_project=str(project),
                   native_solve_elapsed_s=elapsed,steel_mm=job.get('steel_mm',5),gap_mm=job.get('gap_mm',.5))
        row['saved_snapshot_H_sufficient_bound']=sufficient_H(APP,setup,variation,folder/setup,T)
        row['finite_static_checks_pass']=bool(row['PM_eddy_max_W']<=.01 and row['initial_final_flux_relative']<=.02 and row['initial_final_torque_relative']<=.02)
        row['waveform_csv']=str(folder/setup/'native_waveforms.csv');row['waveform_sha256']=sha(row['waveform_csv'])
        report['points'].append(row);write(folder/'worker_partial.json',report)
        if first is None:first=row
        # Bound the Python-side postprocessing cache as well as project lifetime.
        gc.collect();stage('POINT_COMPLETE',completed=len(report['points']),planned=len(points))
    stage('OLD_VARIATION_READBACK')
    reread=extract(APP,first['setup'],None,axis,first['variations'],first['id_A'],first['iq_A'],first['angle_deg'])
    report['old_variation_hashes_exact']=reread['native_axes']==first['native_axes']
    assert report['old_variation_hashes_exact']
    stage('SAVE_PROJECT');APP.save_project()
    stage('CLOSE_DESKTOP');start=time.monotonic();APP.release_desktop(close_projects=True,close_desktop=True);APP=None
    report.update(desktop_close_s=time.monotonic()-start,status='COMPLETE_BOUNDED_NATIVE_CHUNK',
                  project_sha256=sha(project),all_static_checks=all(p['finite_static_checks_pass'] for p in report['points']),
                  all_H_sufficient_bounds=all(p['saved_snapshot_H_sufficient_bound']['all_pass'] for p in report['points']),G4_pass=False)
    guard();write(folder/'worker_result.json',report)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--job',required=True);args=parser.parse_args()
    job=read(args.job);job['_job_file']=args.job
    report=dict(utc=utc(),status='RUNNING',points=[],G4_pass=False);start=time.monotonic()
    try:main(job,report)
    except BaseException as exc:
        report.update(status='FAILED_OR_PARTIAL_CHUNK',error=str(exc),traceback=traceback.format_exc())
        # An external watchdog owns cleanup if a vendor close RPC hangs.
        if APP:
            try:APP.save_project()
            except Exception:pass
            APP.release_desktop(close_projects=True,close_desktop=True)
    finally:
        report['elapsed_s']=time.monotonic()-start
        out=W34/'g4/h22_fullsuite_20261119ag/models'/job['label']/'worker_result.json'
        if out.parent.exists() and not out.exists():write(out,report)
    if report['status']!='COMPLETE_BOUNDED_NATIVE_CHUNK':raise SystemExit(1)
