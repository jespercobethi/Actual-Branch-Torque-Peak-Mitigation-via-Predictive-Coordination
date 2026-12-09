"""Independent four-motor twelve-angle cold FEA screening, no control tasks."""
from pathlib import Path
import sys
import time
import traceback
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,E34,W34,read,write,sha,guard,event,utc
from g4_sector_motion_builder import make_motion
from g4_sector_sampling import parameterize_zero,point_variations,solve_one_step,extract
HERE=Path(__file__).resolve().parent
APP=None


def sufficient_H(app,setup,variation,folder,T):
    boundary=read(Path(f'E:/B_G2_em_20261113_v1/materials/N38AH_{T}C.json'))['linearity_boundary_1percent_Br_H_A_m']
    native=app.available_variations.nominal_variation(dependent_params=False)
    flat=[]
    for name,value in native.items():
        if app.variable_manager.variables[name].sweep:
            flat.extend([name+':=',variation.get(name,[value])[0]])
    rows=[]
    for name in [n for n in app.modeler.object_names if n.startswith('PM')]:
        path=folder/(name+'_Hnorm_last.fld')
        f=app.ofieldsreporter;f.CalcStack('clear');f.EnterQty('H');f.CalcOp('Mag');f.EnterSurf(name);f.CalcOp('Maximum')
        f.CalculatorWrite(str(path),['Solution:=',setup+' : Transient'],[*flat,'Time:=','.000125s'])
        assert path.is_file()
        maximum=float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip());assert np.isfinite(maximum) and maximum>=0
        rows.append(dict(object=name,max_H_norm_A_m=maximum,Hparallel_lower_bound_A_m=-maximum,
                         recoil_linearity_boundary_A_m=boundary,sufficient_margin_A_m=-maximum-boundary,
                         sufficient_bound_pass=bool(-maximum>=boundary),field_file=str(path),sha256=sha(path)))
    f.CalcStack('clear')
    return dict(rows=rows,all_pass=all(r['sufficient_bound_pass'] for r in rows),
                scope='Finite last saved static snapshot and native FEM extrema. Failed sufficient norm bound is inconclusive, not a demagnetization finding.')


def main(report):
    global APP
    guard()
    assert read(R34/'g4_fast_variation_v1.json')['all_pass']
    method=read(R34/'g4_zero_speed_method_v1.json');assert method['all_pass']
    plan=read(HERE/'g4_independent_candidate_protocol_v2.json')
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    angles=sorted(plan['selection']['coarse_angles_deg']+plan['selection']['midpoint_angles_deg'])
    assert np.max(abs(np.asarray(angles)-np.arange(12)*20/12))<1e-12
    folder=W34/'g4/native/candidate_periodic_v1';folder.mkdir(parents=True,exist_ok=False)
    report['protocol_sha256']=sha(HERE/'g4_independent_candidate_protocol_v2.json')
    report['source_files']=[dict(path=str(HERE/name),sha256=sha(HERE/name)) for name in
                           ['g4_candidate_periodic_v1.py','g4_sector_motion_builder.py','g4_sector_static_snapshot.py','g4_sector_sampling.py','g4_native.py','g4_geometry_snapshot.py']]
    for motor in plan['motors']:
        tilt=motor['tilt_deg'];sub=folder/f'V{tilt}_T20_M1';sub.mkdir();project=sub/(sub.name+'.aedt')
        start=time.monotonic();event('g4_periodic','BUILDING',tilt_deg=tilt,project=str(project))
        APP,geom,receipt=make_motion(project,motor['config'],20,axis)
        build_s=time.monotonic()-start;bindings=parameterize_zero(APP,axis)
        write(sub/'geometry_and_resources.json',dict(config=motor['config'],geometry=geom,derived=motor['derived'],receipt=receipt,bindings=bindings))
        own=[]
        for index,angle in enumerate(angles):
            variation=point_variations(APP,0,80,angle);setup=f'G4_Cold_{index:03d}'
            solve_s=solve_one_step(APP,setup,sub)
            row=extract(APP,setup,sub/setup,axis,variation,0,80,angle)
            row.update(tilt_deg=tilt,design_id=motor['config']['design_id'],temperature_C=20,mesh_level=1,
                       steel_mesh_mm=5,airgap_mesh_mm=.5,native_project=str(project),native_solve_elapsed_s=solve_s)
            row['saved_snapshot_H_sufficient_bound']=sufficient_H(APP,setup,variation,sub/setup,20)
            row['finite_static_checks_pass']=bool(row['PM_eddy_max_W']<=.01 and row['initial_final_flux_relative']<=.02 and row['initial_final_torque_relative']<=.02)
            if tilt==20 and index==0:
                full=next(p for p in method['points'] if p['method']=='FULL_MAGNETOSTATIC' and p['angle_deg']==0)
                flux=float(np.linalg.norm(np.array(row['lambda_dq_Wb'][-1])-full['lambda_dq_Wb'])/np.linalg.norm(full['lambda_dq_Wb']))
                torque=abs(row['torque_Nm'][-1]-full['torque_Nm'])/abs(full['torque_Nm'])
                row['new_builder_full_anchor']=dict(flux_relative=flux,torque_relative=torque,passed=flux<=.02 and torque<=.02)
                assert row['new_builder_full_anchor']['passed'],row['new_builder_full_anchor']
            own.append(row);report['points'].append(row)
            write(R34/'g4_candidate_periodic_v1_partial.json',report)
            event('g4_periodic','POINT_COMPLETE',tilt_deg=tilt,angle_deg=angle,completed=len(report['points']),planned=48,
                  torque_Nm=row['torque_Nm'][-1],native_solve_s=solve_s,
                  H_sufficient_pass=row['saved_snapshot_H_sufficient_bound']['all_pass'])
        # Earlier native setups and explicit variations must survive the batch.
        reread=extract(APP,own[0]['setup'],None,axis,own[0]['variations'],0,80,angles[0])
        exact=reread['native_axes']==own[0]['native_axes']
        APP.save_project();release=time.monotonic();APP.release_desktop(close_projects=True,close_desktop=True);APP=None
        torques=np.array([p['torque_Nm'][-1] for p in own]);mean=float(torques.mean());coarse=float(torques[::2].mean())
        change=abs(mean-coarse)/max(abs(mean),1.)
        eligibility=bool(exact and change<=.02 and all(p['finite_static_checks_pass'] and p['saved_snapshot_H_sufficient_bound']['all_pass'] for p in own))
        summary=dict(tilt_deg=tilt,design_id=motor['config']['design_id'],mean12_torque_Nm=mean,mean6_torque_Nm=coarse,
                     mean6_vs12_relative=change,min_torque_Nm=float(torques.min()),max_torque_Nm=float(torques.max()),
                     same_copper_loss_W=1.5*motor['derived']['Rs_phase_20C_ohm']*80**2,
                     eligible_at_coarse_screen=eligibility,old_variation_native_hashes_exact=exact,
                     build_s=build_s,desktop_release_s=time.monotonic()-release,project=str(project),project_sha256=sha(project))
        report['motors'].append(summary);write(R34/'g4_candidate_periodic_v1_partial.json',report);guard()
    pool=[m for m in report['motors'] if m['tilt_deg']!=20 and m['eligible_at_coarse_screen']]
    if pool:
        best=max(m['mean12_torque_Nm'] for m in pool)
        tied=[m for m in pool if m['mean12_torque_Nm']>=best*(1-plan['selection']['tie_relative_band'])]
        selected=min(tied,key=lambda m:(abs(m['tilt_deg']-20),m['tilt_deg']))
        ref=next(m for m in report['motors'] if m['tilt_deg']==20)
        report['provisional_M_new']=dict(**selected,cold_mean_difference_vs_reference_Nm=selected['mean12_torque_Nm']-ref['mean12_torque_Nm'],
                                         selection_final=False,needs='Fullcold/hot anchors,3mesh,24angle holdout,full domain map,rotating/loss/G3 acceptance')
    report.update(status='COMPLETE_INDEPENDENT_PERIODIC_COLD_SCREEN',candidate_selection_final=False,
                  no_G1_performance_used=True,formal_G4_tasks=0,G4_pass=False)


if __name__=='__main__':
    report=dict(utc=utc(),status='RUNNING',points=[],motors=[],G4_pass=False);start=time.monotonic()
    try:main(report)
    except BaseException as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
    finally:
        if APP:
            try:APP.save_project()
            except Exception:pass
            APP.release_desktop(close_projects=True,close_desktop=True)
        report['elapsed_s']=time.monotonic()-start
        out=R34/'g4_candidate_periodic_v1.json';assert not out.exists();write(out,report);guard()
    event('g4_periodic','FINISHED',status=report['status'],elapsed_s=report['elapsed_s'])
    if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
