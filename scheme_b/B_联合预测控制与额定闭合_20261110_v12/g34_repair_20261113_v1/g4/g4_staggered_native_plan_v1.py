"""Construct staged native jobs for the frozen, overlap-free map coordinates."""
import argparse
from collections import defaultdict
from itertools import zip_longest
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import guard,read,utc
from g4_native_queue_runner_v3 import CONTROL, WORK, check_sources, previous_attempt,run,source,write_new

EVIDENCE=WORK/'evidence_v3'
GROUPS=('staggered_v4_train','staggered_v4_angle_holdout','staggered_v4_T80_holdout')
CAP=8


def freeze(plan_path, mesh_view_path, out):
    plan,mesh_view=map(read,(plan_path,mesh_view_path))
    check_sources([plan['original_manifest'],plan['generator'],plan['prior_coordinate_rank_proposal'],
                   mesh_view['previous_failure'],*plan['known_coordinate_provenance']])
    assert mesh_view['clean_holdout_plan']==source(plan_path)
    assert plan['holdout_coordinates_disjoint_from_known_static_observations_and_training'] and not plan['G4_pass']
    parent=read(plan['original_manifest']['path']); check_sources(parent['source_manifest']+parent['independently_reused_sources'])
    template=next(row for row in parent['jobs'] if row['group']=='static_mesh_anchor' and row['mesh_level']==1)
    params=read(template['params']['path']); assert (params['steel_mm'],params['gap_mm'],params['native_cores'])==(5,.5,1)
    coords={GROUPS[0]:plan['new_training'], GROUPS[1]:[
        dict(row,tilt_deg=tilt) for tilt in (20,21) for row in plan['fresh_angle_holdouts_each_motor']], GROUPS[2]:[
        dict(row,tilt_deg=tilt,temperature_C=80) for tilt in (20,21) for row in plan['fresh_T80_holdouts_each_motor']]}
    assert [len(coords[role]) for role in GROUPS]==[1215,192,90]
    jobs=[]; params_dir=out.parent/(out.stem+'_jobs')
    for role,points in coords.items():
        by_design=defaultdict(list)
        for point in points:
            by_design[(point['tilt_deg'],point['temperature_C'])].append({k:point[k] for k in ('id_A','iq_A','angle_deg')})
        arrays=[]
        for (tilt,temp),rows in sorted(by_design.items()):
            source_plane=[]
            for i,start in enumerate(range(0,len(rows),CAP)):
                block=rows[start:start+CAP]; label=f'g4_{role}_V{tilt}_T{temp}_M1_b{i:03d}'
                p=params_dir/(label+'.json')
                write_new(p,dict(params,label=label,tilt_deg=tilt,temperature_C=temp,points=block,purpose=role))
                source_plane.append(dict(template,label=label,group=role,tilt_deg=tilt,temperature_C=temp,points=len(block),
                    params=source(p),native_result=str(WORK/'native_chunks_v2'/label/'worker_result.json'),
                    watchdog_result=str(WORK/'chunk_control_v2'/label/'watchdog_result.json')))
            arrays.append(source_plane)
        # Interleave motor/temperature planes so an initial cap of four tests both motors and endpoint T.
        jobs += [job for row in zip_longest(*arrays) for job in row if job is not None]
    planned=dict(parent,utc=utc(),source_manifest=parent['source_manifest']+[source(p) for p in
                 (plan_path,mesh_view_path,Path(__file__))],jobs=jobs,
                 groups={role:sum(job['group']==role for job in jobs) for role in GROUPS},
                 freeze_plan=source(plan_path),required_M7_view=source(mesh_view_path),static_role_assignments=[],
                 training_points_per_plane=396,retained_hash_verified_training_points=len(plan['reused_training']),
                 point_counts={key:len(row) for key,row in coords.items()},
                 holdouts_allow_after_locked_model_selection_only=True, formal_G4_release=False,G4_pass=False)
    write_new(out,planned)
    print('STAGGERED_NATIVE_PLAN_FROZEN',planned['groups'],planned['point_counts'],out,flush=True)


def run_stage(view_path, qualification_path, tag, stage, n):
    # Only bounded training jobs are enabled here; a separate future loader locks train model
    # coefficients before holdout dispatch. No asserted boolean from a caller can open the holdout.
    assert stage=='train' and 1<=n<=4
    view=read(view_path); q=read(qualification_path);m7=read(view['required_M7_view']['path'])
    check_sources(view['source_manifest']+view['independently_reused_sources']+m7['source_manifest'])
    assert q['schema']=='B_G4_STATIC_ANCHOR_REQUALIFICATION_V4' and q['single_point_requalification_passed']
    assert not q['original_frozen_gate_v3_pass'] and q['preserved_failed_original']==m7['previous_failure']
    m7_job=m7['jobs'][0]; assert previous_attempt(m7_job)[0]=='COMPLETED'
    ref=q['reference_mesh7']; check_sources([ref['raw_waveform'],source(qualification_path)])
    assert ref['source_report']==m7_job['native_result']
    assert [(row['mesh'],row['passed']) for row in q['comparisons']]==[(i,True) for i in range(1,7)]
    from g4_native_queue_runner_v3 import audit_completed_job
    rep=audit_completed_job(m7_job)
    assert rep['passed'] and rep['rows']==[ref]
    run(view_path,tag,[GROUPS[0]],workers=1,max_new=n)
    receipt=read(CONTROL/tag/'result.json')
    if receipt['stop_reason'] not in (None,'EXPLICIT_NEW_JOB_LIMIT'):
        raise RuntimeError(receipt['stop_reason'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('view','plan','mesh-view','qualify'):
        p.add_argument('--'+key,type=Path,required=key=='view')
    p.add_argument('--tag'); p.add_argument('--max-new',type=int,default=4);a=p.parse_args();guard()
    assert a.view.resolve().parent==EVIDENCE.resolve()
    if a.plan: freeze(a.plan,a.mesh_view,a.view)
    if a.tag:run_stage(a.view,a.qualify,a.tag,'train',a.max_new)
    guard()
