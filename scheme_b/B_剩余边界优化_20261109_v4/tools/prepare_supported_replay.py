"""Pure producer/entry repair; frozen model/monitor and56task identities unchanged."""
from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1];dst=ROOT/'src/+gmonsupported';dst.mkdir(exist_ok=False)
for name in ['run_fresh.m','run_windows.m']:
    text=(ROOT/'src/+gmon'/name).read_text(encoding='utf-8').replace('gmon.run_windows()','gmonsupported.run_windows()')
    text=text.replace('fresh_monitor_windows','fresh_monitor_supported_windows').replace('results/fresh_monitor','results/fresh_monitor_supported')
    text=text.replace('fresh_monitor_supported_supported_windows','fresh_monitor_supported_windows')
    text=text.replace('evidence/fresh_monitor_progress.json','evidence/fresh_monitor_supported_progress.json')
    if name=='run_fresh.m':
        needle="file=fullfile(out,[label '__blade_handoff.mat']);"
        addition="""original=load(fullfile(root,'results/fresh_monitor',[label '__blade_handoff.mat']),'r');
  fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
  for fi=1:numel(fields),assert(isequaln(r.(fields{fi}),original.r.(fields{fi})),'gmonsupported:physical','Pure entry repair changed%s',fields{fi});end
  assert(isequaln(cat(3,r.motion.g4_monitor_predictions),cat(3,original.r.motion.g4_monitor_predictions)),'gmonsupported:monitor','Pure entry repair changed forecasts');
  """
        assert needle in text;text=text.replace(needle,addition+needle)
        text=text.replace("'source_manifest','evidence/monitor_frozen.json'", "'source_manifest','evidence/monitor_frozen.json','exact_physical_array_comparisons',numel(fields),'forecast_array_exact',true")
    (dst/name).write_text(text,encoding='utf-8')
entry="""b4_settings=settings;
root='ROOTPATH';assert(batchStartupOptionUsed&&usejava('jvm'));addpath([root '/src']);setup_g1();
gmonsupported.run_fresh();
bweek2.write_json(fullfile(root,'evidence/supported_numerical_done.json'),struct('status','NUMERICAL_COMPLETE_WAITING_INDEPENDENT_AUDIT','tasks',56,'settings_initialized_before_workload',true));
while ~isfile(fullfile(root,'evidence/supported_exit_authorized.json'))
 if isfile(fullfile(root,'evidence/supported_parent_failure.json')),error('gmonsupported:audit','Independent parent audit failed');end
 pause(.25);
end
fprintf('SUPPORTED_BATCH_RETURNING_AFTER_INDEPENDENT_AUDIT\\n');
""".replace('ROOTPATH',ROOT.as_posix())
(ROOT/'tools/supported_entry.m').write_text(entry,encoding='utf-8')
audit=(ROOT/'tools/audit_fresh_monitor.py').read_text(encoding='utf-8')
audit=audit.replace("assert read('evidence/fresh_monitor_process.json')['actual_exit_code']==0", "assert read('evidence/supported_numerical_done.json')['status']=='NUMERICAL_COMPLETE_WAITING_INDEPENDENT_AUDIT'")
audit=audit.replace('results/fresh_monitor_windows','results/fresh_monitor_supported_windows').replace('results/fresh_monitor','results/fresh_monitor_supported')
# Second replacement would duplicate supported in the windows path; normalize.
audit=audit.replace('fresh_monitor_supported_supported_windows','fresh_monitor_supported_windows')
audit=audit.replace('fresh_monitor_independent_progress.json','supported_monitor_independent_progress.json').replace('fresh_monitor_node_audit.csv','supported_monitor_node_audit.csv').replace('fresh_monitor_domain_audit.csv','supported_monitor_domain_audit.csv').replace('fresh_monitor_independent_audit.json','supported_monitor_independent_audit.json')
audit=audit.replace("status='INDEPENDENT_CAUSAL_MONITOR_RAW_AND_HELD_FORECAST_AUDIT_COMPLETE'", "status='INDEPENDENT_NUMERICAL_MONITOR_AUDIT_COMPLETE_PRODUCER_EXIT_PENDING'")
(ROOT/'tools/audit_supported_monitor.py').write_text(audit,encoding='utf-8')
receipt=dict(status='ENTRY_ONLY_REPLAY_FIX_BEFORE_IDENTICAL56TASK_REPLICATION',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    reason='Generic batch launcher omitted explicit settings initialization and parent audit-before-exit handshake used by accepted G0 route. Earlier producer exited0xC0000374 after all numerical commits; that failed exit remains failed.',
    frozen_algorithm_or_monitor_changed=False,validation_outcomes_used_for_tuning=False,
    tasks_are_same56_not56additional_independent_units=True,required_exact_physical_fields=14,required_exact_forecast_arrays=True,
    source_files=[dict(path=str(p.relative_to(ROOT)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [dst/'run_fresh.m',dst/'run_windows.m',ROOT/'tools/supported_entry.m',ROOT/'tools/audit_supported_monitor.py']])
(ROOT/'evidence/supported_replay_plan.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print(receipt['status'])
