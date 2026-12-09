"""One independent single-core native field-map worker, no controller task data.

Each process owns one (geometry,T,mesh) project and unique report/progress files.
All 252 current/angle points and retained native variations are preserved.
"""
import argparse
from pathlib import Path
import sys
import time
import traceback
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,E34,W34,read,write,sha,guard,event,utc
from g4_sector_motion_builder import make_motion
from g4_sector_sampling import parameterize_zero,point_variations,extract
import g4_sector_sampling_singlecore_v1 as onecore
from g4_candidate_periodic_v1 import sufficient_H
HERE=Path(__file__).resolve().parent
APP=None


def main(args,report):
    global APP
    guard();assert read(R34/'g4_fast_singlecore_v1.json')['all_pass']
    plan=read(HERE/'g4_independent_candidate_protocol_v3.json')
    motor=next(m for m in plan['motors'] if m['tilt_deg']==args.tilt)
    proposal=plan['map_proposal'];assert args.temperature in proposal['temperature_C']
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    assert args.label.replace('_','').isalnum()
    folder=W34/'g4/native'/args.label;folder.mkdir(parents=True,exist_ok=False)
    project=folder/(args.label+'.aedt')
    final=R34/(args.label+'.json');partial=R34/(args.label+'_partial.json')
    assert not final.exists() and not partial.exists()
    points=[(id_A,iq_A,i*20/12) for id_A in proposal['Id_A'] for iq_A in proposal['Iq_A'] for i in range(12)]
    # Cold/hot Q80 theta0 anchors precede the rest without changing the grid.
    points.remove((0,80,0.));points.insert(0,(0,80,0.))
    assert len(points)==252 and len(set(points))==252
    protocol=dict(utc=utc(),before_outcomes=True,owner=args.label,tilt_deg=args.tilt,temperature_C=args.temperature,
                  independent_candidate_protocol_sha256=sha(HERE/'g4_independent_candidate_protocol_v3.json'),
                  grid=points,mesh=dict(steel_mm=5,airgap_mm=.5,level=1),
                  requested_native_cores=1,tasks=1,nonlinear_residual=1e-7,stop_s=.000125,time_step_s=.000125,
                  native_source_files=[dict(path=str(HERE/name),sha256=sha(HERE/name)) for name in
                      ['g4_map_worker_v1.py','g4_sector_sampling.py','g4_sector_sampling_singlecore_v1.py',
                       'g4_sector_motion_builder.py','g4_sector_static_snapshot.py','g4_candidate_periodic_v1.py']],
                  purpose='Continuous coenergy fit training data, still pending heldout/mesh/rotating validation',
                  physical_temperature_per_point_uniform=True,formal_G4_tasks=0,G4_pass=False)
    write(folder/'protocol.json',protocol);report.update(protocol=protocol,protocol_sha256=sha(folder/'protocol.json'))
    # Make monitoring independent even when other native workers run.
    def own_event(owner,stage,**kw):event(args.label,stage,**kw)
    onecore.event=own_event
    begin=time.monotonic();APP,geom,receipt=make_motion(project,motor['config'],args.temperature,axis)
    report['build_desktop_s']=time.monotonic()-begin
    report['bindings']=parameterize_zero(APP,axis)
    write(folder/'definition.json',dict(config=motor['config'],geometric=motor['geometric'],derived=motor['derived'],receipt=receipt))
    prior=read(ROOT/'reports/g2_em_repair_20261113_v1/AH_static_study.json')
    anchor=next(p for p in prior['points'] if p['temperature_C']==args.temperature and p['mesh_level']==1 and p['point']=='Q80') if args.tilt==20 else None
    first=None
    for index,(id_A,iq_A,angle) in enumerate(points):
        variations=point_variations(APP,id_A,iq_A,angle);setup=f'G4_Map_{index:04d}'
        native_s=onecore.solve_one_step(APP,setup,folder)
        row=extract(APP,setup,folder/setup,axis,variations,id_A,iq_A,angle)
        row.update(design_id=motor['config']['design_id'],tilt_deg=args.tilt,temperature_C=args.temperature,
                   mesh_level=1,native_project=str(project),native_solve_elapsed_s=native_s)
        row['saved_snapshot_H_sufficient_bound']=sufficient_H(APP,setup,variations,folder/setup,args.temperature)
        if index==0 and anchor:
            flux=float(np.linalg.norm(np.array(row['lambda_dq_Wb'][-1])-anchor['lambda_dq_Wb'])/np.linalg.norm(anchor['lambda_dq_Wb']))
            torque=abs(row['torque_Nm'][-1]-anchor['torque_Nm'])/max(abs(anchor['torque_Nm']),1.)
            row['G2_same_angle_anchor']=dict(flux_relative=flux,torque_relative=torque,passed=flux<=.02 and torque<=.02)
            assert row['G2_same_angle_anchor']['passed'],row['G2_same_angle_anchor']
        row['finite_static_checks_pass']=bool(row['PM_eddy_max_W']<=.01 and row['initial_final_flux_relative']<=.02 and row['initial_final_torque_relative']<=.02)
        report['points'].append(row);write(partial,report)
        if first is None:first=row
        if (index+1)%28==0 or index==251:
            again=extract(APP,first['setup'],None,axis,first['variations'],first['id_A'],first['iq_A'],first['angle_deg'])
            exact=again['native_axes']==first['native_axes']
            report['native_old_variation_requeries'].append(dict(after_completed=index+1,old_setup=first['setup'],hashes_exact=exact))
            assert exact,'Earlier native variation changed or disappeared'
            APP.save_project();guard()
        event(args.label,'MAP_POINT_COMPLETE',completed=len(report['points']),planned=252,
              Id_A=id_A,Iq_A=iq_A,angle_deg=angle,torque_Nm=row['torque_Nm'][-1],
              H_sufficient_pass=row['saved_snapshot_H_sufficient_bound']['all_pass'])
    APP.save_project();release=time.monotonic();APP.release_desktop(close_projects=True,close_desktop=True);APP=None
    report.update(status='COMPLETE_FINITE_TRAINING_MAP_PENDING_VALIDATION',project=str(project),project_sha256=sha(project),
                  desktop_release_s=time.monotonic()-release,
                  all_finite_static_checks_pass=all(p['finite_static_checks_pass'] for p in report['points']),
                  all_sampled_H_sufficient_pass=all(p['saved_snapshot_H_sufficient_bound']['all_pass'] for p in report['points']),
                  G4_pass=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--label',required=True);parser.add_argument('--tilt',type=int,required=True)
    parser.add_argument('--temperature',type=int,required=True);args=parser.parse_args()
    report=dict(utc=utc(),status='RUNNING',points=[],native_old_variation_requeries=[],G4_pass=False);start=time.monotonic()
    try:main(args,report)
    except BaseException as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
    finally:
        if APP:
            try:APP.save_project()
            except Exception:pass
            APP.release_desktop(close_projects=True,close_desktop=True)
        report['elapsed_s']=time.monotonic()-start
        out=R34/(args.label+'.json');assert not out.exists();write(out,report);guard()
    event(args.label,'FINISHED',status=report['status'],completed=len(report['points']),elapsed_s=report['elapsed_s'])
    if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
