"""Export motion and loss axes from a preserved, already-solved failed case on a copy."""
import argparse
import csv
import math
import os
import shutil
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from g34_common import G2, guard, read, sha, utc
from g4_native import setup_aedt
from g4_native_evidence_v3 import digest, rotor_frame, source, write_new
from g4_native_queue_runner_v3 import CONTROL, WORK, available_to_start, check_sources, live_resources


def main(failed_path, receipt_path, tag):
    guard()
    assert tag.isascii() and tag.replace('_','').isalnum()
    failed=read(failed_path);receipt=read(receipt_path)
    assert failed['status']=='FAILED_OR_PARTIAL_LOSS_CASE' and receipt['actual_exit_code'] != 0
    assert 'Moving1.Position' in failed['traceback'] and 'AssertionError' in failed['traceback']
    assert Path(receipt['worker_result']).resolve()==failed_path.resolve()
    assert sha(receipt['log'])==receipt['log_sha256']
    project=Path(failed['project']); projects=project.with_suffix('.aedtresults')
    assert project.parent.resolve().is_relative_to((WORK/'native_loss_v2').resolve())
    assert not project.with_suffix('.aedt.lock').exists()
    assert not (CONTROL/'pause.native_queue').exists()
    lock=CONTROL/'active.lock'
    write_new(lock,dict(pid=os.getpid(),tag=tag,utc=utc(),purpose='reopen_readonly_copy'))
    app=None
    try:
        preflight=live_resources()
        stop,_=available_to_start(preflight,preflight,[])
        assert not stop,stop
        original=[project, *sorted(path for path in projects.rglob('*') if path.is_file())]
        assert len(original)>2 and all(path.resolve().is_relative_to(project.parent.resolve()) for path in original)
        assert sum(path.stat().st_size for path in original) < 1024**3
        before=[source(path) for path in original]
        out=WORK/'reverse_readback_v1'/tag
        out.mkdir(parents=True,exist_ok=False)
        copy=out/project.name
        shutil.copy2(project,copy);shutil.copytree(projects,copy.with_suffix('.aedtresults'))
        assert all(sha(out/Path(row['path']).relative_to(project.parent))==row['sha256'] for row in before)
        print('FAILED_NATIVE_COPY_VERIFIED', out, flush=True)
        app=setup_aedt()(project=str(copy),design='G2Sector',solution_type='TransientXY',
                         version='2024.2',non_graphical=True,new_desktop=True)
        assert 'G4Signed500' in app.setup_names
        band=next(obj for obj in app.boundaries if 'Angular Velocity' in obj.props)
        motion_settings={name:str(value) for name,value in band.props.items()}
        job=failed['job'];planned=job['points'][0]; dt=job['dt_s']; t=np.arange(round(.08/dt)+1)*dt
        required=['Moving1.Position','Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss',
                  'CoreLoss(Stator)','CoreLoss(RotorSteel)','SolidLoss(PM0_R)','SolidLoss(PM1_L)']
        required += [f'{q}(Phase{ph})' for q in ['InputCurrent','FluxLinkage','InducedVoltage'] for ph in 'ABC']
        cols={}; axes=[]
        for name in required:
            data=app.post.get_solution_data(expressions=name,setup_sweep_name='G4Signed500 : Transient',
                report_category='Transient',primary_sweep_variable='Time',domain='Sweep')
            assert data,name
            x,y=(np.ravel(a) for a in data.get_expression_data(name,convert_to_SI=True))
            assert x.shape==y.shape==t.shape and np.max(np.abs(x-t))<1e-10 and np.isfinite(y).all(),name
            cols[name]=y
            axes.append(dict(quantity=name,count=len(x),first_s=float(x[0]),last_s=float(x[-1]),
                         native_axis_sha256=digest(x),native_values_sha256=digest(y)))
        app.release_desktop(close_projects=True,close_desktop=True); app=None
        raw=out/'diagnostic_original_native_axes.csv'
        with raw.open('x',encoding='utf-8',newline='') as f:
            w=csv.writer(f);w.writerow(['time_s',*cols]);w.writerows(np.column_stack([t,*cols.values()]))
        ap=out/'diagnostic_original_quantity_hashes.json';write_new(ap, axes)
        angle=cols['Moving1.Position']; model=planned['rpm']*math.pi/30*t
        difference=angle-model
        drift={}
        for m in (1,3,6):
            period=2*math.pi/m
            wrapped=(difference+period/2)%period-period/2
            corrected=angle-period*np.rint(difference/period)
            drift[str(m)]=dict(modulo_match_error_rad=float(np.max(abs(wrapped))),
                               signed_rpm_after_unwrap=float(np.polyfit(t,corrected,1)[0]*30/math.pi))
        axis=read(G2/'frozen_dq_axis_AH.json')['axis_d'];phi=math.atan2(axis[1],axis[0])
        errors={}
        for name,pos in [('raw_position',angle),('planned_signed_position', model),('opposite_position',-model)]:
            current=rotor_frame(cols,'InputCurrent',3*pos+phi)
            errors[name]=np.max(np.abs(current-np.array([[planned['id_A']],[planned['iq_A']]])),axis=1).tolist()
        check_sources(before)
        p=out/'diagnostic_result.json'
        write_new(p,dict(schema='B_G4_REVERSE_MOTION_EXISTING_SOLVE_READBACK_V1',utc=utc(),
            failed_worker=source(failed_path),receipt=source(receipt_path),untouched_original_asset_count=len(before),
            original_project=before[0],copied_original_assets_before_and_after_sha256_exact=True,
            detached_project_without_native_solve=True,motion_settings=motion_settings,
            initial_position_rad=float(angle[0]),last_position_rad=float(angle[-1]),
            first_angle_increments_rad=np.diff(angle)[:6].tolist(),
            raw_linear_fit_rpm=float(np.polyfit(t,angle,1)[0]*30/math.pi),planned_signed_rpm=planned['rpm'],
            raw_position_expected_signed_max_error_rad=float(np.max(abs(difference))),
            raw_position_expected_opposite_max_error_rad=float(np.max(abs(angle+model))),
            modulo_periodicity_diagnostics=drift,command_dq_error_max_A=errors,
            exact_raw_export=source(raw),axes=source(ap),
            reverse_trace_accepted=False, G4_pass=False,real_thermal_rating_pass=False))
        print('REVERSE_MOTION_DIAGNOSED',p,flush=True)
    finally:
        if app is not None:
            app.release_desktop(close_projects=True,close_desktop=True)
        if read(lock)['pid']==os.getpid():
            lock.unlink()
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--failed',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True)
    p.add_argument('--tag',required=True);a=p.parse_args();main(a.failed,a.receipt,a.tag)
