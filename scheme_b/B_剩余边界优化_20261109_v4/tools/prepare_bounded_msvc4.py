from pathlib import Path
import json,hashlib,datetime,ast
root=Path(__file__).resolve().parents[1];target=root/'config/bounded_msvc4_protocol.json';assert not target.exists()
jobs=[]
for prefix,count,base,cohort,outer in [('W',40,3384300,'random',False),('T',16,3384400,'stress',False),('R',24,3385800,'random',True),('Q',16,3385900,'stress',True)]:
    for index in range(1,count+1):jobs.append(dict(case_id=f'{prefix}{index:03d}',sample_index=index,seed_base=base,cohort=cohort,outer_interval=outer,sample_split='independent_outer_interval' if outer else 'independent_monitor'))
assert len(jobs)==96
plan=dict(status='DECLARED_BEFORE_BOUNDED_PRODUCTION_TEST',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),chunk_size=4,total_tasks=96,total_chunks=24,jobs=jobs,
    algorithm_coefficients_tasks_and_resources_changed=False,new_statistical_units=0,
    independent40_role='Same40alreadygeneratedandindependentlyauditedtasks. Replay adds0newunits and cannot replace first-generation freeze.',
    native_backend='ExistingClangMSVC3DLLs, explicitMATLABAPI; no installation change',
    lifecycle='All trajectories and heldwindows for4cases completed; clear numerical temporaries after eachcase; clear mex after functionreturns; natural batch exit WITHOUTpause/auditwait; independent audit onlyAFTERactualexit0',
    pre_exit_audit_wait=False,post_exit_independent_audit_required=True,all24_natural_exit_codes_required=0,
    stop_on_first_bad_exit_or_audit=True,failed_chunks_never_overwritten=True,chunk_budget_minutes=15,
    long_session_crashes_preserved=True,root_vendor_corruption_identified=False,arbitrary_MATLAB_GUI_or_task_sizes_certified=False)
target.write_text(json.dumps(plan,indent=2),encoding='utf-8')
for name in ['audit_bounded_msvc4_chunk.py']:ast.parse((root/'tools'/name).read_text(encoding='utf-8'))
shared=json.loads((root/'evidence/msvc_combined_source_freeze.json').read_text(encoding='utf-8'))['files']
for f in shared:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256']
paths=list((root/'src/+gbatch4').glob('*.m'))+[root/p for p in ['tools/bounded_msvc4_entry.m','tools/audit_bounded_msvc4_chunk.py','tools/run_bounded_msvc4.ps1','config/bounded_msvc4_protocol.json']]
files=shared+[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
(root/'evidence/bounded_msvc4_source_freeze.json').write_text(json.dumps(dict(status='BOUNDED_BATCH_SOURCE_FROZEN_BEFORE_REPLAY',utc=plan['utc'],files=files),indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in plan.items() if k!='jobs'},indent=2));print('Frozen',len(files),'entries')
