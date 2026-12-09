from pathlib import Path
import csv,json,hashlib,re,math

def verify(run,manifest,progress):
    run=Path(run)
    read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
    sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    counts=read(run/'config/job_counts.json')
    stages=['observed_baselines','ablations','development','calibration','context_development','validation']
    assert sum(counts[s] for s in stages)==176
    prior={};recoverable={};reviews=[]
    for file in sorted((run/'evidence').glob('resume_review_*.json')):
        review=read(file)
        assert review['schema']=='g0_authorized_resume_v1'
        assert review['manifest_id']==manifest['manifest_id']
        assert review['user_confirmed_manual_interruption'] and review['user_requested_resume']
        assert review['producer_runner_unchanged'] and review['producer_code_and_config_unchanged']
        assert review['numerical_acceptance_gate_unchanged']
        history=Path(review['archived_attempt'])
        old=read(history/'evidence/run_manifest.json')
        assert old['manifest_id']==manifest['manifest_id']
        previous=read(history/'evidence/pipeline_progress.json')
        assert all(r.get('exit_code') in [None,0] for r in previous['records']),'Native/nonzero failures cannot be silently reclassified as a manual interruption'
        for row in review['verified_committed_tasks']:
            key=(row['stage'],row['label']);prior[key]=row;recoverable.pop(key,None)
        for row in review['verified_uncommitted_mats']:
            assert row['complete_mat_verified']
            key=(row['stage'],row['label']);recoverable[key]=row;prior.pop(key,None)
        reviews.append(str(file))
    roster={}
    for stage in stages:
        folder=run/'results'/stage
        assert not list(folder.glob('*_FAILED.json'))
        rows={}
        for file in folder.glob('*_DONE.json'):
            done=read(file);label=done['label']
            assert done['manifest_id']==manifest['manifest_id']
            mat=folder/(label+'.mat');csv_path=folder/(label+'_metrics.csv')
            assert sha(mat)==done['mat_sha256'] and sha(csv_path)==done['csv_sha256']
            metrics=list(csv.DictReader(csv_path.open(encoding='utf-8-sig',newline='')))
            assert len(metrics)==1
            task=int(float(metrics[0]['task_id']));assert task not in rows
            rows[task]=(label,done)
        assert set(rows)==set(range(1,counts[stage]+1))
        roster[stage]=rows
    records=[];kinds={'new_integration':0,'verified_prior_commit':0,'recovered_complete_MAT':0};covered=set()
    for record in progress['records']:
        match=re.fullmatch(r"run_week4_batch\('([^']+)',(\d+),(\d+)\);",record['command'])
        if not match:continue
        stage,worker,parts=match.group(1),int(match.group(2)),int(match.group(3))
        expected_parts=manifest['workers_concurrent']*math.ceil(counts[stage]/(manifest['workers_concurrent']*manifest['max_tasks_per_process']))
        assert parts==expected_parts and record['status']=='DONE' and record['exit_code']==0
        tasks=[i for i in range(1,counts[stage]+1) if (i-1)%parts==worker-1]
        assert len(tasks)<=manifest['max_tasks_per_process']
        log=Path(record['log']).read_text(encoding='utf-8',errors='replace')
        task_records=[]
        for task in tasks:
            label,done=roster[stage][task];key=(stage,label)
            assert (stage,task) not in covered;covered.add((stage,task))
            if key in prior:
                old=prior[key]
                assert done['mat_sha256']==old['mat_sha256'] and done['csv_sha256']==old['csv_sha256']
                kind='verified_prior_commit'
            elif key in recoverable:
                old=recoverable[key]
                assert done['mat_sha256']==old['mat_sha256']
                assert re.search(r'^RECOVERED_ARTIFACTS '+re.escape(label)+r'\s*$',log,re.M)
                kind='recovered_complete_MAT'
            else:
                assert re.search(r'^DONE '+re.escape(label)+r'\s',log,re.M),'No fresh execution or reviewed resume provenance: '+label
                kind='new_integration'
            kinds[kind]+=1;task_records.append(dict(task_id=task,label=label,provenance=kind))
        records.append(dict(phase=record['phase'],worker=worker,tasks=len(tasks),exit_code=record['exit_code'],task_provenance=task_records))
    assert len(covered)==176 and sum(kinds.values())==176
    result=dict(status='EXECUTION_PROVENANCE_VERIFIED',trajectory_tasks=176,production_worker_invocations=len(records),
                max_actual_tasks=max(r['tasks'] for r in records),workers_concurrent=manifest['workers_concurrent'],
                all_current_exit_zero=True,authorized_resume_reviews=reviews,task_kinds=kinds,details=records,
                numerical_acceptance_gate_unchanged=True)
    (run/'evidence/execution_provenance_verified.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result
