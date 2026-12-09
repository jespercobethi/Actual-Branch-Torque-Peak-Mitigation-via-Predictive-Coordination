"""One-step vs five-step and retained solved-variation native probe."""
import shutil
from pathlib import Path
import sys
import time
import traceback
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,W34,read,write,sha,guard,event,utc
from g4_native import setup_aedt
from g4_sector_sampling import parameterize_zero,point_variations,extract
from g4_sector_sampling_singlecore_v1 import solve_one_step
HERE=Path(__file__).resolve().parent
APP=None


def main(report):
    global APP
    guard();prior=read(R34/'g4_zero_speed_method_v1.json');assert prior['all_pass']
    source=Path('E:/B_G2_em_20261113_v1/models/MotionAH20/MotionAH20.aedt')
    folder=W34/'g4/native/fast_singlecore_v1';folder.mkdir(parents=True,exist_ok=False)
    project=folder/'FastVariations.aedt';shutil.copyfile(source,project)
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    protocol=dict(utc=utc(),before_outcomes=True,source_project=str(source),source_sha256=sha(source),
                  angles_deg=[0,2.5,5],id_A=0,iq_A=80,temperature_C=20,one_step_stop_s=.000125,
                  flux_torque_one_vs_five_relative_limit=.02,PM_eddy_absolute_W_limit=.01,
                  previous_variation_requery_relative_limit=1e-9,all_quantities_original_axes_checked=True,
                  same_desktop_multiple_setups=True,cores=1,tasks=1,concurrent_owned_candidate_worker_requested_cores=4,background_load_disclosed=True,formal80_started=False,G4_pass=False)
    out=HERE/'g4_fast_singlecore_protocol_v1.json';assert not out.exists();write(out,protocol);report['protocol']=protocol
    start=time.monotonic()
    APP=setup_aedt()(project=str(project),design='G2Sector',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    report['desktop_start_elapsed_s']=time.monotonic()-start
    report['bindings']=parameterize_zero(APP,axis)
    for index,angle in enumerate(protocol['angles_deg']):
        variation=point_variations(APP,0,80,angle)
        setup=f'G4_Fast{index:03d}'
        elapsed=solve_one_step(APP,setup,folder)
        row=extract(APP,setup,folder/setup,axis,variation,0,80,angle)
        row['native_solve_elapsed_s']=elapsed
        previous=next(p for p in prior['points'] if p['method']=='SECTOR_ZERO_SPEED' and p['angle_deg']==angle)
        a=np.array(row['lambda_dq_Wb'][-1]);b=np.array(previous['native_lambda_dq_Wb'][-1])
        flux=float(np.linalg.norm(a-b)/np.linalg.norm(b))
        torque=abs(row['torque_Nm'][-1]-previous['native_torque_Nm'][-1])/max(abs(previous['native_torque_Nm'][-1]),1.)
        row['five_step_comparison']=dict(flux_relative=flux,torque_relative=torque,
                                         passed=flux<=.001 and torque<=.001 and row['PM_eddy_max_W']<=.01)
        report['points'].append(row);write(R34/'g4_fast_singlecore_v1_partial.json',report)
        event('g4_singlecore','POINT_COMPLETE',angle_deg=angle,native_solve_s=elapsed,export_s=row['field_export_elapsed_s'],five_step=row['five_step_comparison'])
    for row in report['points']:
        again=extract(APP,row['setup'],None,axis,row['variations'],row['id_A'],row['iq_A'],row['angle_deg'])
        changes={key:float(np.max(abs(np.asarray(again[key])-row[key]))) for key in ['lambda_dq_Wb','torque_Nm','position_rad','current_dq_A']}
        check=dict(setup=row['setup'],max_absolute_changes=changes,passed=all(v<=1e-9 for v in changes.values()),
                   native_axis_value_hashes_exact=again['native_axes']==row['native_axes'])
        report['requeries'].append(check)
    APP.save_project();start=time.monotonic();APP.release_desktop(close_projects=True,close_desktop=True);APP=None
    report['desktop_release_elapsed_s']=time.monotonic()-start
    report.update(status='COMPLETE_FAST_VARIATION_PROBE',project=str(project),project_sha256=sha(project),
                  all_pass=all(p['five_step_comparison']['passed'] for p in report['points']) and all(p['passed'] and p['native_axis_value_hashes_exact'] for p in report['requeries']),
                  old_source_unchanged=sha(source)==protocol['source_sha256'],G4_pass=False)


if __name__=='__main__':
    report=dict(utc=utc(),status='RUNNING',points=[],requeries=[],G4_pass=False);start=time.monotonic()
    try:main(report)
    except BaseException as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc(),all_pass=False)
    finally:
        if APP:
            try:APP.save_project()
            except Exception:pass
            APP.release_desktop(close_projects=True,close_desktop=True)
        report['elapsed_s']=time.monotonic()-start
        out=R34/'g4_fast_singlecore_v1.json';assert not out.exists();write(out,report);guard()
    event('g4_singlecore','FINISHED',status=report['status'],all_pass=report.get('all_pass'),elapsed_s=report['elapsed_s'])
    if not report.get('all_pass'):raise SystemExit(1)
