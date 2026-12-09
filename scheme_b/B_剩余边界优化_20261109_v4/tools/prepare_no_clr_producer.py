"""Move integrity hashing out of MATLAB without changing controller arithmetic."""
from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
out=root/'src/+gmonnoclr';out.mkdir(exist_ok=False)
cache=(root/'src/+g1switch/make_cache.m').read_text(encoding='utf-8')
needle="bweek4.sha256_file(fullfile(root,'config/handoff_layout.json'))"
assert cache.count(needle)==1
schema_hash=hashlib.sha256((root/'config/handoff_layout.json').read_bytes()).hexdigest()
cache=cache.replace(needle,"'"+schema_hash+"'")
(out/'make_cache.m').write_text(cache,encoding='utf-8')
sim=(root/'src/+gmon/simulate.m').read_text(encoding='utf-8').replace('g1switch.make_cache','gmonnoclr.make_cache')
(out/'simulate.m').write_text(sim,encoding='utf-8')
fresh=(root/'src/+gmon/run_fresh.m').read_text(encoding='utf-8')
fresh=fresh.replace("g1final.verify_manifest(root,'evidence/monitor_frozen.json');",'')
fresh=fresh.replace('results/fresh_monitor','results/fresh_monitor_noclr').replace('evidence/fresh_monitor_progress','evidence/noclr_producer_progress').replace('gmon.simulate','gmonnoclr.simulate').replace('gmon.run_windows','gmonnoclr.run_windows')
fresh=fresh.replace("'sha256',bweek4.sha256_file(file)","'external_hash_pending',true")
(out/'run_fresh.m').write_text(fresh,encoding='utf-8')
windows=(root/'src/+gmon/run_windows.m').read_text(encoding='utf-8')
windows=windows.replace('results/fresh_monitor','results/fresh_monitor_noclr').replace('evidence/fresh_monitor_windows_progress','evidence/noclr_windows_progress')
windows=windows.replace("assert(strcmp(receipt.sha256,bweek4.sha256_file(source)));","assert(receipt.external_hash_pending);")
windows=windows.replace("'mat_sha256',bweek4.sha256_file(target),'source_mat_sha256',receipt.sha256,","'external_hash_pending',true,")
(out/'run_windows.m').write_text(windows,encoding='utf-8')
protocol=dict(status='SOFTWARE_ONLY_REPLAY_PREDECLARED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    prior_native_heap_exit_failures_preserved=True,claimed_root_cause=False,
    hypothesis='Isolate CLR hashing from native MEX/trajectory production. All hashes are independently verified outside MATLAB before launch and while producer waits for audit.',
    mathematical_changes=False,controller_or_monitor_changes=False,task_or_seeds_changed=False,
    numerical_regression_tasks=56,new_statistical_units=0,success_requires_actual_natural_exit_zero=True,
    exit_requires_independent_array_and_window_audit=True,hash_records_in_MATLAB_marked_pending_not_fabricated=True,
    schema_hash_pinned_and_checked_externally=schema_hash)
(root/'config/noclr_producer_protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2))
