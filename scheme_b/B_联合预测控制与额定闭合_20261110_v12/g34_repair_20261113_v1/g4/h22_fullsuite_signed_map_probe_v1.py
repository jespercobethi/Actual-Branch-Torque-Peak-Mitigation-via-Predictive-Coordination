"""Probe wide signed-current states after H22 point/heat qualification."""
import argparse
import itertools
import math
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_native_queue_runner_v3 import (GIB,audit_completed_job,check_sources,live_resources,
    available_to_start,previous_attempt,run as native_run,source,write_new)
from g4_audit_native_setup_readback_v3 import check_project
from g4_native_storage_plan_v3 import footprint
from h22_initial_protocol_v1 import edit
from h22_fullsuite_new_location_v1 import NEW,PLAN

EXT=NEW/'S_release'/'h22_wide_field_finite_probe_manifest.json'
SQ=NEW/'electromagnetic/h22_native_and_thermal_summary.json'


def prepare():
    guard()
    root=read(PLAN);check_sources(root['source_manifest'])
    ready=NEW/'S_release/h22_S_input_and_release_preflight.json'
    assert not read(ready)['S_native_or_closed_loop_ran_here']
    location="g4/h22_fullsuite_20261119ag/"
    w=HERE/'h22_fullsuite_signed_static_worker_v1.py'
    v=HERE/'h22_fullsuite_signed_static_watchdog_v1.py'
    w0=HERE/'h22_static_worker_v1.py';v0=HERE/'h22_static_watchdog_v1.py'
    wref=edit(w0,w,[
       ('assert math.hypot(id_A,iq_A)<=150 and id_A<=0 and iq_A>0',
        'assert math.hypot(id_A,iq_A)<=150 and -65<=id_A<=0 and abs(iq_A)<=140'),
       ("folder=W34/'g4/h22_20261119_v1/static'/label",f"folder=W34/'{location}models'/label"),
       ("out=W34/'g4/h22_20261119_v1/static'/job['label']",f"out=W34/'{location}models'/job['label']")])
    vref=edit(v0,v,[
       ("worker=HERE/'h22_static_worker_v1.py'","worker=HERE/'h22_fullsuite_signed_static_worker_v1.py'"),
       ("control=W34/'g4/h22_20261119_v1/control_static'/label",f"control=W34/'{location}control'/label"),
       ("progress=W34/'g4/h22_20261119_v1/static'/label",f"progress=W34/'{location}models'/label"),
       ("result=W34/'g4/h22_20261119_v1/static'/label",f"result=W34/'{location}models'/label")])
    points=[]
    for T,q in ((20,94),(120,102)):
        coarse=[(0,0),(0,136),(0,-136),(-52,q),(-52,-q),(-52,0),(-65,120),(-65,-120)]
        batch=[dict(id_A=d,iq_A=q,angle_deg=a) for (d,q),a in itertools.product(coarse,[0,5])]
        for i in range(2):
            subset=batch[i*8:(i+1)*8]
            assert len(subset)==8 and max(math.hypot(r['id_A'],r['iq_A']) for r in subset)<=150
            label=f'h22a_signed_map_T{T}_b{i}'
            f=NEW/'model_jobs'/(label+'.json')
            write_new(f,dict(label=label,tilt_deg=20,temperature_C=T,steel_mm=5,gap_mm=.5,points=subset,
                    purpose='H22new_location_signed_current_coverage_probe_only',native_cores=1))
            points.append(dict(kind='static',label=label,group=label,tilt_deg=20,temperature_C=T,mesh_level=1,
                params=source(f),watchdog=vref,points=len(subset),
                native_result=str(NEW/'models'/label/'worker_result.json'),
                watchdog_result=str(NEW/'control'/label/'watchdog_result.json')))
    write_new(EXT,dict(schema='B_G4_NATIVE_RESUMABLE_QUEUE_V3',utc=utc(),jobs=points,groups={r['group']:1 for r in points},
        source_manifest=root['source_manifest']+[source(p) for p in (PLAN,ready,w0,v0,Path(__file__))]+[wref,vref],
        independently_reused_sources=[],requires_actual_solved_and_accepted_thermal_summary=str(SQ),
        purpose='Expand signed dq finite evidence; no training of the eventual map or S release here.',
        H22_closed_loop_or_G4_accepted=False,G4_pass=False))
    guard();print('H22_NEW_LOCATION_SIGNED_MAP_32_PROBES_PREPARED',EXT,flush=True)


def run(tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    thermal=read(SQ)
    assert thermal['inputs']==source(PLAN) and thermal['conditional_electromagnetic_five_new_native_points_pass']
    assert thermal['conditional_thermal_pass'] and not thermal['G4_pass']
    staged=read(EXT);check_sources(staged['source_manifest']+[thermal['thermal']])
    receipts=[]
    for j in staged['jobs']:
        base=live_resources()
        why,_=available_to_start(base,base,[])
        if why:raise RuntimeError(why)
        assert footprint(NEW)['rounded_4KiB_bytes']+.14*GIB<=2*GIB
        s,_=previous_attempt(j)
        if s=='PENDING':
            native_run(EXT,tag+'_'+j['label'],[j['group']],workers=1,max_new=1)
        else:
            assert s=='COMPLETED'
        p=audit_completed_job(j)
        assert p['passed'] and len(p['rows'])==j['points']
        raw=check_project(j)
        assert len(raw['native_profiles'])==j['points']
        r=NEW/'S_release'/(j['label']+'_signed_static_readback.json')
        write_new(r,dict(utc=utc(),inputs=source(j['params']['path']),cast_ordinary_native_saved_settings=raw,
                    independent_static_readback=p,G4_pass=False))
        receipts.append(source(r))
    result=NEW/'S_release/h22_signed_map_32_probe_summary.json'
    write_new(result,dict(utc=utc(),native_result=receipts,verified_point_count=32,
        native_signed_loss_field_and_independent_fit_still_needed_for_formal_S=True,
        numerical_sampling_pilot_only=True,G4_pass=False))
    guard()
    print('H22_WIDE_FIELD_EVIDENCE_RECORDED_NOT_AN_S_RESULT',result,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--tag')
    a=p.parse_args()
    if a.prepare:prepare()
    if a.tag:run(a.tag)
