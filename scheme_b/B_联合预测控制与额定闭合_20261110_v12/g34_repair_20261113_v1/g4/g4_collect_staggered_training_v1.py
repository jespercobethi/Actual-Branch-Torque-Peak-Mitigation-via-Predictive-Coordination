"""Independently bind reuse and new static training results; do not open holdout outputs."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import guard,read,utc
from g4_native_queue_runner_v3 import (WORK, audit_completed_job,check_sources,previous_attempt,source,write_new)
from g4_audit_native_setup_readback_v3 import check_project
from g4_staggered_holdout_freeze_v4 import key


def row_key(row):
    return (row['tilt_deg'],*key(row['temperature_C'],row))


def collect(view_path,output):
    guard()
    view=read(view_path);check_sources(view['source_manifest']+view['independently_reused_sources'])
    plan=read(view['freeze_plan']['path']);parent=read(plan['original_manifest']['path'])
    layout=read(plan['prior_coordinate_rank_proposal']['path'])
    assert plan['holdout_coordinates_disjoint_from_known_static_observations_and_training']
    known={row_key(row):row for row in parent['independently_reused_rows'] if row['mesh_level']==1}
    train_jobs=[];readbacks=[]
    for job in parent['jobs']:
        if job['group']!='static_mesh_anchor' or job['mesh_level']!=1:
            continue
        assert previous_attempt(job)[0]=='COMPLETED'
        audit=audit_completed_job(job);assert audit['passed']
        for row in audit['rows']:known.setdefault(row_key(row),row)
        check_project(job)
    points={}
    for item in plan['reused_training']:
        k=row_key(item);row=known[k];assert row['raw_waveform']==item['raw_waveform'] and k not in points
        check_sources([item['raw_waveform']]);points[k]=row
    assert len(points)==369
    new_target={row_key(row) for row in plan['new_training']}; assert len(new_target)==1215
    assert not (set(points)&new_target)
    statuses=Counter()
    for job in view['jobs']:
        if job['group']!='staggered_v4_train':
            continue
        status,receipt=previous_attempt(job);statuses[status]+=1
        item=dict(label=job['label'],stage=status,watchdog=receipt)
        if status=='COMPLETED':
            audit=audit_completed_job(job);assert audit['passed']
            readbacks.append(check_project(job))
            for row in audit['rows']:
                k=row_key(row);assert k in new_target and k not in points and row['mesh_level']==1
                points[k]=row
        train_jobs.append(item)
    total=Counter((key[0],key[1]) for key in points)
    planned={row_key(dict(row,tilt_deg=tilt,temperature_C=temp)) for tilt in (20,21) for temp in (20,120)
             for row in layout['training_coordinates_each_temperature_and_motor']}
    assert set(points).issubset(planned) and len(planned)==1584
    eligible=set(points)==planned and all(status=='COMPLETED' for status in statuses)
    result=dict(schema='B_G4_STAGGERED_TRAINING_READBACK_V1',utc=utc(),collector=source(__file__),
        native_plan=source(view_path),staggered_coordinate_plan=view['freeze_plan'],
        hash_and_native_axes_verified_reused_points=369,new_points_verified=len(points)-369,
        training_status_by_plane=[dict(tilt_deg=tilt,temperature_C=temp,observed=cnt,planned=396)
                                  for (tilt,temp),cnt in sorted(total.items())],
        native_training_status_counts=statuses,unopened_new_native_holdouts=True,
        native_saved_one_core_readbacks=readbacks,training_jobs=train_jobs,
        eligible_for_staggered_model_fit=eligible,physical_G4_release=False,G4_pass=False)
    # Partial checkpoints retain only the counters and paths; avoid duplicating real raw histories.
    if eligible: result['measured_training_points']=list(points.values())
    assert output.resolve().is_relative_to((WORK/'evidence_v3').resolve())
    write_new(output,result)
    print('STAGGERED_NATIVE_TRAINING_READBACK',len(points),'of 1584',dict(statuses),'can_fit',eligible,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();collect(a.plan,a.output)
