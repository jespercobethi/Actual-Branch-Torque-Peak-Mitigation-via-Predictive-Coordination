"""Reuse already verified same-geometry V20 field training rows, never blind outcomes."""
from collections import Counter,defaultdict
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import W34,guard,read,utc
from g4_collect_staggered_training_v1 import row_key
from g4_fit_native_coenergy_v3 import PROTOCOL,measured_features
from g4_native_queue_runner_v3 import (
    audit_completed_job,check_sources,previous_attempt,source,write_new)
from h22_fullsuite_new_location_v1 import NEW,PLAN

E=W34/'g4/evidence_v3'
COLD=E/'native_staggered_memory_recovery_view_20261119q.json'
SNAPSHOT=NEW/'S_release'/'h22_V20_S_measured_training_coverage.json'


def geometry_alias(p0,p1):
    # Both native workers refer to the exact same frozen V20 configuration.
    paths=lambda p:[r for r in p['source_manifest'] if Path(r['path']).name=='g4_independent_candidate_protocol_v3.json']
    a,b=paths(p0),paths(p1)
    assert a and b
    check_sources(a+b)
    assert all(r==a[0] for r in a+b)
    src=read(a[0]['path'])
    config=next(r for r in src['motors'] if r['tilt_deg']==20)
    assert config['config']['geometry']['stack_length_mm']==180
    return a[0],config['derived']['design_id']


def gather():
    v=read(COLD);check_sources(v['source_manifest']+v['independently_reused_sources'])
    f=read(v['freeze_plan']['path']);check_sources([v['freeze_plan'],f['original_manifest'],f['prior_coordinate_rank_proposal']])
    parent=read(f['original_manifest']['path'])
    cfg,id_=geometry_alias(v,read(PLAN))
    reused_cache={row_key(x):x for x in parent['independently_reused_rows'] if x['mesh_level']==1 and x['tilt_deg']==20}
    anchors=[j for j in parent['jobs'] if j['group']=='static_mesh_anchor' and j['mesh_level']==1 and j['tilt_deg']==20]
    for j in anchors:
        assert previous_attempt(j)[0]=='COMPLETED'
        rr=audit_completed_job(j);assert rr['passed']
        for z in rr['rows']:
            reused_cache.setdefault(row_key(z),z)
    data={}
    for a in f['reused_training']:
        if a['tilt_deg']!=20:continue
        k=row_key(a);q=reused_cache[k]
        assert a['raw_waveform']==q['raw_waveform'] and k not in data
        check_sources([a['raw_waveform']]);data[k]=q
    total_reused=len(data)
    native_states=Counter()
    for j in v['jobs']:
        if j['group']!='staggered_v4_train' or j['tilt_deg']!=20:continue
        state,_=previous_attempt(j)
        native_states[state]+=1
        if state!='COMPLETED':continue
        a=audit_completed_job(j);assert a['passed']
        for z in a['rows']:
            q=row_key(z);assert q not in data and z['mesh_level']==1
            data[q]=z
    layout=read(f['prior_coordinate_rank_proposal']['path'])
    wanted={row_key(dict(p,temperature_C=T,tilt_deg=20)):dict(p,temperature_C=T,tilt_deg=20)
            for p in layout['training_coordinates_each_temperature_and_motor'] for T in (20,120)}
    assert set(data).issubset(wanted) and len(wanted)==792
    return data,wanted,layout,total_reused,native_states,cfg,id_


def run():
    guard()
    data,expected,layout,n_reuse,states,mat,model_id=gather()
    p=read(PROTOCOL)
    ranks=[]
    for T in (20,120):
        subset=[z for z in data.values() if z['temperature_C']==T]
        assert subset
        for b in layout['family_terms']:
            terms=[tuple(n) for n in b['terms']]
            f,_=measured_features(subset,terms,p)
            u=f.reshape(-1,len(terms))
            norm=np.linalg.norm(u,axis=0)
            valid=norm>1e-14
            x=u[:,valid]/norm[valid]
            d=np.linalg.svd(x,compute_uv=False)
            rank=int(sum(d>d[0]*1e-10))
            ranks.append(dict(T_C=T,training_points=len(subset),term_count=len(terms),declared_label=b['name'],
                full_rank=bool(rank==len(terms)),rank=rank,unobservable_columns=len(terms)-int(valid.sum()),
                scaled_condition_number=(float(d[0]/d[-1]) if rank==len(terms) else None)))
    filled=Counter(z['temperature_C'] for z in data.values())
    # Store coordinate requests and source identifiers only once per missing point.
    missing=[v for k,v in expected.items() if k not in data]
    cov=Counter((r['temperature_C'],r['id_A'],r['iq_A']) for r in data.values())
    write_new(SNAPSHOT,dict(schema='B_H22_S_V20_TRAINING_COVERAGE_REAL_SOURCE_ONLY_V1',utc=utc(),
        loaded_sources=[source(COLD),source(PLAN),source(PROTOCOL),source(Path(__file__)),mat],
        physical_stator_rotor_winding_and_material_configuration_id=model_id,
        inherited_v20_training_from_verified_reuse_count=n_reuse,additional_completed_v20_samples=len(data)-n_reuse,
        old_job_status_counts=dict(states),measured_points=len(data),expected_training_planes=792,
        counts_by_temperature_C=filled,measured_table=list(data.values()),predeclared_missing_coordinates=missing,
        condition_on_available_training_only=ranks,old_blind_holdout_outputs_opened=False,
        scope='Only the original-task narrow-current transfer proposal (proposed Id ±2 A, Iq ±82 A). '
              'Do not extrapolate to the 150 A H22 rated-current domain or claim a signed-speed loss model.',
        S_trajectories_run=0,S_release=False,G4_pass=False))
    guard()
    print('H22_S_SAME_GEOMETRY_V20_COVERAGE',len(data),'missing',len(missing),dict(filled),SNAPSHOT,flush=True)


if __name__=='__main__':
    run()
