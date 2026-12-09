from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1];runid='bounded_msvc4_v1';folder=root/'results'/runid
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
freeze=root/'evidence/bounded_msvc4_source_freeze.json';source_digest=sha(freeze)
for f in read(freeze)['files']:assert sha(root/f['path'])==f['sha256'],f['path']
summaries=[];artifacts=[];pids=set()
for index in range(1,25):
    p=read(folder/f'chunks/{index:03d}_process.json');a=read(folder/f'chunks/{index:03d}_AUDIT.json')
    assert p['actual_exit_code']==0 and not p['timed_out'] and a['status']=='PASS_BOUNDED_CHUNK_NATURAL_EXIT_AND_POST_EXIT_AUDIT'
    assert a['source_manifest_sha256']==source_digest and a['tasks']==4
    assert p['pid'] not in pids;pids.add(p['pid'])
    assert read(folder/f'chunks/{index:03d}_CLEANUP_DONE.json')['controller_modules_unloaded']
    for f in a['artifacts']:assert sha(root/f['path'])==f['sha256'];artifacts.append(f)
    summaries.append(a)
assert len(list((folder/'trajectories').glob('*.mat')))==96 and len(list((folder/'windows').glob('*.mat')))==96
keys=['tasks','exact_physical_arrays','exact_controller_monitor_updates','independent_raw_metric_checks','held_windows','exact_window_fields','byte_exact_CSVs']
totals={k:sum(a[k] for a in summaries) for k in keys}
assert totals['tasks']==96 and totals['held_windows']==4858 and totals['byte_exact_CSVs']==288
result=dict(status='PASS_DECLARED_BOUNDED4_PRODUCTION_AND_POST_EXIT_AUDITS',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),run_id=runid,chunk_size=4,
    actual_processes=24,all_actual_exit_codes=[0]*24,all_numerical_and_integrity_audits_pass=True,**totals,
    known_software_regression_tasks=56,unique_new_interval_tasks_first_generated_earlier=40,additional_statistical_units_from_replay=0,
    data_match_original_MSVC96_numeric_artifacts=True,source_manifest_sha256=source_digest,
    root_native_vendor_bug_identified=False,legacy_long_production_failure_reclassified=False,arbitrary_MATLAB_GUI_and_workload_certified=False,
    pending_separate_checks=['two independent read-only MATLAB readbacks','strict new full-stack timing'],artifacts=artifacts)
target=root/'reports/bounded_msvc4_production_acceptance.json';assert not target.exists();target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='artifacts'},indent=2))
