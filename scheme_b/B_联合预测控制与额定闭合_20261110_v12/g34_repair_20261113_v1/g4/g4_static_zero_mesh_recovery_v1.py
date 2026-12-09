"""Preserve the failed M1–M3 anchor; diagnose the same zero-current point at finer meshes."""
from pathlib import Path
import argparse
from g4_native_queue_runner_v3 import (WORK, CONTROL, check_sources, static_mesh_gate, run,
                                      audit_completed_job, previous_attempt, source, write_new)
from g34_common import guard, read, utc


GROUP = 'diagnostic_V21_cold_zero_mesh_refinement'
MESHES = ((4,1.5,.15),(5,1.2,.10),(6,.9,.075))
COORD = dict(id_A=0, iq_A=0, angle_deg=0)


def prepare(parent_path, failure_path, out):
    parent=read(parent_path); failed=read(failure_path)
    assert failed['manifest']==source(parent_path) and not failed['mesh']['passed']
    check_sources(parent['source_manifest']+parent['independently_reused_sources'])
    current=static_mesh_gate(parent)
    failures=[v for v in current['point_checks'] if not v['passed']]
    assert len(failures)==1 and failures[0]['tilt_deg']==21 and failures[0]['temperature_C']==20
    assert failures[0]['compared_mesh']==2 and failures[0]['reference_mesh']==3
    assert [i for i,x in enumerate(failures[0]['torque_errors']) if x>.02]==[5]
    assert tuple(current['comparison_coordinates'][5])==(0,0,0)
    old=next(j for j in parent['jobs'] if j['label']=='g4_nq3_static_mesh_anchor_V21_T20_M3_b000')
    prior=read(old['params']['path']); assert prior['points'][5]==COORD and prior['native_cores']==1
    jobs=[]; config_dir=out.parent/(out.stem+'_jobs')
    for lev,steel,gap in MESHES:
        label=f'g4_V21_T20_cogging_zero_M{lev}_20261118c'
        config=dict(prior,label=label,points=[COORD],steel_mm=steel,gap_mm=gap,purpose=GROUP)
        params=config_dir/(label+'.json'); write_new(params,config)
        jobs.append(dict(old,label=label,group=GROUP,params=source(params),points=1,mesh_level=lev,
            native_result=str(WORK/'native_chunks_v2'/label/'worker_result.json'),
            watchdog_result=str(WORK/'chunk_control_v2'/label/'watchdog_result.json')))
    manifest=dict(parent,utc=utc(),parent_manifest=source(parent_path),frozen_failed_gate=source(failure_path),
        source_manifest=parent['source_manifest']+[source(parent_path), source(failure_path),source(__file__)],
        jobs=jobs,groups={GROUP:len(jobs)},static_role_assignments=[],
        diagnostic_only=True,original_mesh_gate_replaced=False,formal_G4_map_release=False,
        predeclared_refinement=dict(coordinate=COORD,T_C=20,tilt_deg=21,meshes=MESHES,
            compare_raw_signed_value_without_enforced_symmetry=True,absolute_torque_tolerance_Nm=.02,
            flux_relative_tolerance=.02,retain_old_and_all_new_points=True,
            check_fine_triplet_levels=[4,5,6], no_claim_that_new_local_triplet_releases_original_map=True),G4_pass=False)
    write_new(out,manifest)
    print(f'COGGING_REFINE_FROZEN {out} 3 isolated one-point jobs',flush=True)


def collect(manifest_path, out):
    import numpy as np
    manifest=read(manifest_path); path=Path(manifest['parent_manifest']['path']); parent=read(path)
    check_sources(manifest['source_manifest']); rows=[]
    for lev in (1,2,3):
        j=next(x for x in parent['jobs'] if x['label']==f'g4_nq3_static_mesh_anchor_V21_T20_M{lev}_b000')
        assert previous_attempt(j)[0]=='COMPLETED'; rows.append(audit_completed_job(j)['rows'][5])
    for j in manifest['jobs']:
        assert previous_attempt(j)[0]=='COMPLETED',j['label']
        q=audit_completed_job(j); assert q['passed']; rows.extend(q['rows'])
    assert [q['mesh_level'] for q in rows]==[1,2,3,4,5,6]
    assert all(q['tilt_deg']==21 and q['temperature_C']==20 and all(q[k]==v for k,v in COORD.items()) for q in rows)
    base=rows[-1]; pairs=[]
    for r in rows[:-1]:
        dT=abs(r['Te_Nm']-base['Te_Nm']); lam=np.asarray(base['lambda_dq_Wb']);
        dL=float(np.linalg.norm(lam-r['lambda_dq_Wb'])/max(np.linalg.norm(lam),1e-6))
        pairs.append(dict(mesh=r['mesh_level'],paired_with_mesh=6,absolute_torque_difference_Nm=dT,
            torque_delta_over_original_floor=dT/max(abs(base['Te_Nm']),1.), relative_flux_difference=dL,
            passes_same_threshold=bool(dT/max(abs(base['Te_Nm']),1.)<=.02 and dL<=.02)))
    result=dict(utc=utc(),schema='B_G4_COLD_ZERO_CURRENT_MESH_DIAGNOSIS_V1',manifest=source(manifest_path),
        failed_original=manifest['frozen_failed_gate'],rows=rows,comparisons=pairs,
        local_fine_triplet_pass=all(q['passes_same_threshold'] for q in pairs if q['mesh']>=4),
        original_mesh_gate_pass=False,formal_G4_release=False,real_thermal_rating_pass=False)
    write_new(out,result)
    print('COGGING_REFINE_DIAGNOSED',result['local_fine_triplet_pass'],out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--parent',type=Path,required=True)
    p.add_argument('--failure',type=Path); p.add_argument('--view',type=Path,required=True)
    p.add_argument('--run-tag'); p.add_argument('--output',type=Path);a=p.parse_args();guard()
    assert a.view.resolve().is_relative_to(WORK.resolve()) and a.parent.resolve().is_relative_to(WORK.resolve())
    if a.failure:prepare(a.parent,a.failure,a.view)
    if a.run_tag:run(a.view,a.run_tag,[GROUP],workers=1,max_new=0)
    if a.output:
        assert a.output.resolve().is_relative_to(WORK.resolve());collect(a.view,a.output)
    guard()
