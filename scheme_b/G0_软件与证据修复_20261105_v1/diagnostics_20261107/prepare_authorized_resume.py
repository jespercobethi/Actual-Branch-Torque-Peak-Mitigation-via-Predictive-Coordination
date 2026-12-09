from pathlib import Path
from datetime import datetime,timezone
import json,csv,hashlib,shutil,io
from scipy.io import loadmat
import numpy as np

base=Path(__file__).resolve().parent.parent
run=base/'runs/full_regression_v9_original_guarded_jvm_20261107'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest=read(run/'evidence/run_manifest.json')
assert not (base/'G0_ACCEPTANCE_DONE.json').exists()
assert sha(base/'tools/run_repair_pipeline.ps1')==manifest['runner_sha256']
for item in manifest['run_files']:
    assert sha(run/item['path'])==item['sha256'],item['path']
for item in manifest['source_files']:
    assert sha(base/'work'/item['path'])==item['sha256'],item['path']
assert not list((run/'results').rglob('*_FAILED.json'))
stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
history=run/'resume_history'/('user_interrupt_'+stamp)
assert not history.exists()
history.mkdir(parents=True)
for folder in ['evidence','logs','runner_scripts']:
    shutil.copytree(run/folder,history/folder)
for name in ['original_guarded_continuation_plan.json','original_guarded_continuation_status.json','original_guarded_continuation.log']:
    shutil.copy2(base/'evidence'/name,history/name)
plan=read(base/'evidence/original_guarded_continuation_plan.json')
for item in plan['sources']:
    source=base/item['path'];assert sha(source)==item['sha256'].lower(),item['path']
    target=history/'source_before_resume'/item['path'];target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
committed=[];uncommitted=[]
for folder in (run/'results').iterdir():
    if not folder.is_dir():continue
    for file in folder.glob('*.mat'):
        assert '.partial' not in file.name
        done=file.with_name(file.stem+'_DONE.json')
        if done.exists():
            q=read(done);csv_path=file.with_name(file.stem+'_metrics.csv')
            assert q['manifest_id']==manifest['manifest_id'] and sha(file)==q['mat_sha256'] and sha(csv_path)==q['csv_sha256']
            row=list(csv.DictReader(csv_path.open(encoding='utf-8-sig',newline='')))
            assert len(row)==1
            committed.append(dict(stage=folder.name,label=file.stem,task_id=int(float(row[0]['task_id'])),mat_sha256=q['mat_sha256'],csv_sha256=q['csv_sha256']))
        else:
            data=file.read_bytes();q=loadmat(io.BytesIO(data),variable_names=['r','row'],struct_as_record=False,squeeze_me=True,mat_dtype=True)
            r=q['r'];row=q['row']
            reference_path=base.parent/'week4_20261026_v1/results'/folder.name/file.name
            prior=loadmat(reference_path,variable_names=['r'],struct_as_record=False,squeeze_me=True,mat_dtype=True)['r']
            assert r.x.shape==prior.x.shape and 14 in r.x.shape and np.isfinite(r.x).all()
            assert len(r.motion)==len(prior.motion) and np.array_equal(r.t,prior.t)
            uncommitted.append(dict(stage=folder.name,label=file.stem,task_id=int(row.task_id),mat_sha256=hashlib.sha256(data).hexdigest(),complete_mat_verified=True,states=list(r.x.shape),motion_updates=len(r.motion)))
assert len(committed)==23 and len(uncommitted)==1
assert uncommitted[0]['label']=='observed_W007__request_replay' and uncommitted[0]['stage']=='ablations'
review=dict(schema='g0_authorized_resume_v1',event_id=stamp,created_utc=datetime.now(timezone.utc).isoformat(),
            user_confirmed_manual_interruption=True,user_requested_resume=True,
            manifest_id=manifest['manifest_id'],producer_runner_unchanged=True,producer_code_and_config_unchanged=True,
            archived_attempt=str(history),verified_committed_tasks=committed,verified_uncommitted_mats=uncommitted,
            numerical_acceptance_gate_unchanged=True,no_new_trajectories_from_other_attempts_or_probes=True,
            acceptance_provenance_update_required='The existing final report counts only DONE log lines and must also audit verified same-manifest skip/recovery events after an authorized interruption')
review_file=run/'evidence'/('resume_review_'+stamp+'.json')
review_file.write_text(json.dumps(review,ensure_ascii=False,indent=2),encoding='utf-8')
active_failure=run/'evidence/pipeline_failure.json'
archived_failure=run/'evidence'/('pipeline_failure_user_interrupt_'+stamp+'.json')
assert active_failure.exists() and not archived_failure.exists()
active_failure.rename(archived_failure)
print(json.dumps(dict(review=str(review_file),committed_verified=len(committed),complete_uncommitted_MATs=len(uncommitted),same_manifest=True,no_reintegration_needed=True),ensure_ascii=True))
