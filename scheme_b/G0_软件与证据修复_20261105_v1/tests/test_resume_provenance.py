from pathlib import Path
import sys,json,csv,hashlib,shutil

base=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(base/'tools'))
from verify_execution_provenance import verify
root=base/'tools/test_runs/resume_provenance_20261107'
assert not root.exists(),'Preserve previous resume-provenance test evidence'
root.mkdir(parents=True)
counts=dict(observed_baselines=8,ablations=16,development=24,calibration=8,context_development=24,validation=96)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
write=lambda p,q:p.write_text(json.dumps(q,indent=2),encoding='utf-8')

def fixture(name,resume=False):
    run=root/name;(run/'evidence').mkdir(parents=True);(run/'config').mkdir();(run/'logs').mkdir()
    manifest=dict(manifest_id='SYNTHETIC_METADATA_ONLY_NEVER_A_SCIENTIFIC_RUN',workers_concurrent=1,max_tasks_per_process=1)
    write(run/'config/job_counts.json',counts);write(run/'evidence/run_manifest.json',manifest)
    records=[];all_rows=[]
    for stage,n in counts.items():
        folder=run/'results'/stage;folder.mkdir(parents=True)
        for task in range(1,n+1):
            label=f'{stage}_fixture_{task:03}';mat=folder/(label+'.mat');mat.write_bytes(b'SYNTHETIC METADATA FIXTURE - NOT A MAT FILE')
            metric=folder/(label+'_metrics.csv')
            with metric.open('w',newline='') as file:writer=csv.DictWriter(file,fieldnames=['task_id']);writer.writeheader();writer.writerow(dict(task_id=task))
            done=dict(label=label,manifest_id=manifest['manifest_id'],mat_sha256=sha(mat),csv_sha256=sha(metric));write(folder/(label+'_DONE.json'),done)
            row=dict(stage=stage,label=label,task_id=task,mat_sha256=done['mat_sha256'],csv_sha256=done['csv_sha256']);all_rows.append(row)
            log=run/'logs'/f'{label}.log';index=len(all_rows)
            text='' if resume and index<=23 else (f'RECOVERED_ARTIFACTS {label}\n' if resume and index==24 else f'DONE {label} result\n')
            log.write_text(text,encoding='utf-8')
            records.append(dict(phase=stage+str(task),worker=1,command=f"run_week4_batch('{stage}',{task},{n});",log=str(log),status='DONE',exit_code=0))
    if resume:
        history=run/'resume_history/fixture';(history/'evidence').mkdir(parents=True)
        write(history/'evidence/run_manifest.json',manifest);write(history/'evidence/pipeline_progress.json',dict(records=[dict(exit_code=0)]))
        recovered=dict(all_rows[23],complete_mat_verified=True)
        review=dict(schema='g0_authorized_resume_v1',manifest_id=manifest['manifest_id'],user_confirmed_manual_interruption=True,user_requested_resume=True,
                    producer_runner_unchanged=True,producer_code_and_config_unchanged=True,numerical_acceptance_gate_unchanged=True,archived_attempt=str(history),
                    verified_committed_tasks=all_rows[:23],verified_uncommitted_mats=[recovered])
        write(run/'evidence/resume_review_fixture.json',review)
    return run,manifest,dict(records=records),all_rows

fresh,m,p,_=fixture('fresh');q=verify(fresh,m,p);assert q['task_kinds']==dict(new_integration=176,verified_prior_commit=0,recovered_complete_MAT=0)
resumed,m,p,rows=fixture('resumed',True);q=verify(resumed,m,p);assert q['task_kinds']==dict(new_integration=152,verified_prior_commit=23,recovered_complete_MAT=1)
row=rows[0];folder=resumed/'results'/row['stage'];mat=folder/(row['label']+'.mat');mat.write_bytes(b'TAMPERED SYNTHETIC DATA')
done_path=folder/(row['label']+'_DONE.json');done=json.loads(done_path.read_text());done['mat_sha256']=sha(mat);write(done_path,done)
rejected=False
try:verify(resumed,m,p)
except AssertionError:rejected=True
assert rejected,'Updating current DONE must not erase a mismatch with a reviewed pre-interruption hash'
result=dict(checks=3,passed=3,scope='Synthetic provenance-only fixtures; no MATLAB or scientific trajectories',fresh_complete_pass=True,
            same_manifest_resume_skip_and_recovery_pass=True,changed_prior_data_even_with_updated_DONE_rejected=True,full_G0_pass=False)
write(root/'resume_provenance_checks.json',result);print(json.dumps(result))
