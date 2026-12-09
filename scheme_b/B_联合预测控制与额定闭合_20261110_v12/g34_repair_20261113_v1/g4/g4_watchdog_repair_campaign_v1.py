"""New execution view for the exact failed 8 coordinates; preserve failed/frozen evidence."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_memory_monitor_v1 import regress
from g4_native_queue_runner_v3 import (
    CONTROL, WORK, audit_completed_job, check_sources, previous_attempt, source, write_new)
from g4_audit_native_setup_readback_v3 import check_project

E=WORK/'evidence_v3'
FAILED='g4_staggered_v4_train_V21_T20_M1_b004'
RETRY=FAILED+'_memretry_20261119q'
WATCH=HERE/'g4_chunk_watchdog_mem_v3.py'


def verify_plan_lineage(view_path,base_ref):
    if source(view_path)==base_ref:
        return True
    view=read(view_path)
    assert view['same_physics_watchdog_repair']['original_view']==base_ref
    check_sources([base_ref,view['same_physics_watchdog_repair']['old_attempt'],
                   view['same_physics_watchdog_repair']['old_artifact_diagnostic']])
    parent=read(base_ref['path'])
    for key in ('schema','groups','freeze_plan','required_M7_view','independently_reused_sources',
                'point_counts','training_points_per_plane'):
        assert view[key]==parent[key]
    assert len(view['jobs'])==len(parent['jobs'])
    changes=0
    for old,new in zip(parent['jobs'],view['jobs'],strict=True):
        if old==new: continue
        assert new['watchdog']==source(WATCH)
        if old['label']!=FAILED:
            assert new==dict(old,watchdog=source(WATCH))
        else:
            changes+=1
            pending=dict(old,watchdog=source(WATCH),label=RETRY,params=new['params'],
                         native_result=str(WORK/'native_chunks_v2'/RETRY/'worker_result.json'),
                         watchdog_result=str(WORK/'chunk_control_v2'/RETRY/'watchdog_result.json'))
            assert new==pending
            check_sources([old['params'],new['params']])
            assert read(new['params']['path'])==dict(read(old['params']['path']),label=RETRY)
    assert changes==1
    return True


def derive(path,target,edits):
    content=path.read_text(encoding='utf-8-sig')
    for old,new in edits:
        assert content.count(old)==1,(path,old,content.count(old))
        content=content.replace(old,new)
    if target.suffix=='.py':
        compile(content,str(target),'exec')
    with target.open('x',encoding='utf-8',newline='\n') as fp:
        fp.write(content)
    return source(target)


def prepare(parent_path, out):
    guard()
    assert out.resolve().parent==E.resolve()
    parent=read(parent_path)
    check_sources(parent['source_manifest']+parent['independently_reused_sources'])
    failure=CONTROL/'staggered_train_20261119g'/(FAILED+'_attempt.json')
    a=read(failure);check_sources([a['output_log']])
    assert a['audit_error']=="RuntimeError('INCOMPLETE_PRIOR_ATTEMPT')" and a['actual_exit_code']==1
    old_log=Path(a['output_log']['path']).read_text(encoding='utf-8-sig')
    assert "'int' and 'NoneType'" in old_log and "PrivateMemorySize64" in old_log
    diag=E/'staggered_b004_watchdog_incomplete_diagnostic_20261119p.json'
    d=read(diag)
    assert d['failed_attempt']==source(failure) and d['saved_artifact_numeric_recheck']
    assert not d['completed_watchdog_proven'] and d['accepted_training_points_here']==0
    old_watch=HERE/'g4_chunk_watchdog_v2.py'
    assert source(old_watch) in parent['source_manifest']
    edits=[
        ('HERE=Path(__file__).resolve().parent','HERE=Path(__file__).resolve().parent\nfrom g4_memory_monitor_v1 import memory_sample'),
        ('            now=time.monotonic();rows=process_snapshot();owned=descendants(rows,child.pid)\n'
         "            memory=memory_rows([r['ProcessId'] for r in owned if r['Name'].lower() in ('python.exe','ansysedt.exe','maxwell2dcomengine.exe')])\n"
         "            private=sum(r['PrivateMemorySize64'] for r in memory)",
         '            private,owned,telemetry,measurement_stop=memory_sample(child,process_snapshot,descendants,memory_rows)\n'
         "            if measurement_stop=='CHILD_EXITED':break\n"
         '            now=time.monotonic()\n'),
        ('stage_age_s=now-last_changed,private_bytes=private,completed=completed,',
         'stage_age_s=now-last_changed,private_bytes=private,completed=completed,memory_refreshes=telemetry,'),
        ("            if private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'",
         "            if measurement_stop:reason=measurement_stop\n"
         "            elif private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'")]
    sources=[derive(old_watch,WATCH,edits),source(HERE/'g4_memory_monitor_v1.py')]
    update_import=('EVIDENCE = WORK / \'evidence_v3\'',
                   'from g4_watchdog_repair_campaign_v1 import verify_plan_lineage\n\nEVIDENCE = WORK / \'evidence_v3\'')
    sources.append(derive(HERE/'g4_staggered_train_resume_v2.py',HERE/'g4_staggered_train_resume_mem_v3.py',
                          [update_import,("assert pilot['native_plan'] == source(view_path)",
                                           "assert verify_plan_lineage(view_path,pilot['native_plan'])")]))
    sources.append(derive(HERE/'g4_staggered_close_static_v1.py',HERE/'g4_staggered_close_static_mem_v2.py',
                          [update_import,("assert read(budget['inputs'][1]['path'])['native_plan'] == source(view_path)",
                                           "assert verify_plan_lineage(view_path,read(budget['inputs'][1]['path'])['native_plan'])")]))
    root=HERE.parent
    mapname=parent_path.name
    sources.append(derive(root/'run_g4_staggered_training_20261119.ps1',root/'run_g4_staggered_training_mem_20261119.ps1',
                          [(mapname,out.name),('g4_staggered_train_resume_v2.py','g4_staggered_train_resume_mem_v3.py')]))
    sources.append(derive(root/'run_g4_static_successor_20261119.ps1',root/'run_g4_static_successor_mem_20261119.ps1',
                          [(mapname,out.name),('g4_staggered_close_static_v1.py','g4_staggered_close_static_mem_v2.py')]))
    jobs=[]
    reuses=0
    for job in parent['jobs']:
        status,_=previous_attempt(job)
        if status=='COMPLETED':
            reuses+=job['points'];jobs.append(job);continue
        if job['label']==FAILED:
            assert status=='INCOMPLETE_PRIOR_ATTEMPT' and job['points']==8
            p=out.parent/(out.stem+'_jobs')/(RETRY+'.json')
            write_new(p,dict(read(job['params']['path']),label=RETRY))
            jobs.append(dict(job,label=RETRY,watchdog=source(WATCH),params=source(p),
                         native_result=str(WORK/'native_chunks_v2'/RETRY/'worker_result.json'),
                         watchdog_result=str(WORK/'chunk_control_v2'/RETRY/'watchdog_result.json')))
            continue
        assert status=='PENDING'
        jobs.append(dict(job,watchdog=source(WATCH)))
    assert reuses==144
    proof=dict(original_view=source(parent_path),old_attempt=source(failure),old_artifact_diagnostic=source(diag),
        retained_native_receipted_training_points=reuses,preserved_failed_solve_count_not_accepted=8,
        memory_cap_GiB=2.5,existing_new_native_scheduling_min_free_RAM_GiB=3,
        native_worker_same_source=source(HERE/'g4_chunk_worker_v2.py'),only_watchdog_and_failed_attempt_label_changed=True,
        verified_monitor_edge_cases=regress())
    write_new(out,dict(parent,utc=utc(),jobs=jobs,same_physics_watchdog_repair=proof,
          source_manifest=parent['source_manifest']+sources+[source(Path(__file__)),source(parent_path),source(failure),source(diag)]))
    assert verify_plan_lineage(out,proof['original_view'])
    guard()
    print('NATIVE_WATCHDOG_RECOVERY_VIEW_READY',out,flush=True)


def retry_check(view_path, out):
    guard()
    view=read(view_path)
    assert verify_plan_lineage(view_path,view['same_physics_watchdog_repair']['original_view'])
    j,=[r for r in view['jobs'] if r['label']==RETRY]
    reference=read(view['same_physics_watchdog_repair']['old_artifact_diagnostic']['path'])
    state, refs=previous_attempt(j)
    assert state=='COMPLETED'
    wd=read(j['watchdog_result']); a=audit_completed_job(j); native=check_project(j)
    assert a['passed'] and len(a['rows'])==len(native['native_profiles'])==8
    assert wd['actual_exit_code']==0 and wd['samples'] and wd['hard_timeout_or_memory_stop'] is None
    assert wd['worker_sha256']==source(HERE/'g4_chunk_worker_v2.py')['sha256']
    assert all(r['private_bytes'] is not None and r['private_bytes']<=2.5*2**30 for r in wd['samples'])
    maximum=max(r['private_bytes'] for r in wd['samples'])
    shape=lambda r:(r['tilt_deg'],r['temperature_C'],r['id_A'],r['iq_A'],r['angle_deg'])
    paired=list(zip(reference['rows'],a['rows'],strict=True))
    assert all(shape(o)==shape(n) for o,n in paired)
    max_te=max(abs(o['Te_Nm']-n['Te_Nm']) for o,n in paired)
    write_new(out,dict(schema='B_G4_INDEPENDENT_MEMORY_RETRY_READBACK_V1',utc=utc(),view=source(view_path),actual_worker_exit_code=0,
        original_failure=view['same_physics_watchdog_repair']['old_attempt'],numeric_8_verified=True,
        actual_source_receipts=refs,native_setup=native,actual_peak_private_GiB=maximum/2**30,
        sampled_watchdog_refreshes=sum(len(r['memory_refreshes']) for r in wd['samples']),
        max_torque_difference_same_coordinate_Nm=max_te,G4_pass=False))
    print('NATIVE_WATCHDOG_RETRY_ACCEPTED_8',maximum/2**30,max_te,out,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--view',type=Path,required=True)
    p.add_argument('--original',type=Path)
    p.add_argument('--check-out',type=Path)
    args=p.parse_args()
    if args.original:
        prepare(args.original,args.view)
    else:
        retry_check(args.view,args.check_out)
