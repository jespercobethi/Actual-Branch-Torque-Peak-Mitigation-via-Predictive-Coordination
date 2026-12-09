from common import *
old=(ROOT/'src/export_cfg_input.m').read_text(encoding='utf-8')
text=old.replace('function export_cfg_input(','function export_cfg_input_v2(',1)
a="truecap=interp1(s.capacity_schedule(:,1),s.capacity_schedule(:,2:end),min(max(times,s.capacity_schedule(1,1)),s.capacity_schedule(end,1)),mode);"
b="reported=interp1(s.capacity_schedule(:,1),s.capacity_schedule(:,2:end),min(max(max(0,times-s.report_delay),s.capacity_schedule(1,1)),s.capacity_schedule(end,1)),mode);"
assert a in text and b in text
text=text.replace(a,"if size(s.capacity_schedule,1)==1\n truecap=repmat(s.capacity_schedule(1,2:end),count+1,1);reported=truecap;\nelse\n "+a)
text=text.replace(b,b+'\nend')
p=ROOT/'src/export_cfg_input_v2.m';assert not p.exists();p.write_text(text,encoding='utf-8')
p=ROOT/'tools/export_interval_entry_v2.m';assert not p.exists();p.write_text((ROOT/'tools/export_interval_entry.m').read_text(encoding='utf-8').replace('export_cfg_input(','export_cfg_input_v2(').replace('/inputs_interval\'', '/inputs_interval_v2\''),encoding='utf-8')
(WORK/'inputs_interval_v2').mkdir()
(WORK/'inputs_observed96').mkdir()
write(ROOT/'reports/export_v1_diagnostics.json',dict(utc=utc(),development_actual_exit=0,development_clean_shutdown=False,development_exit_errors="Settings unidentified in exit; numeric inputs retained and zero-gain physical regression exact",interval_v1_actual_exit=1,interval_v1_cause='Vectorized exporter called interp1 on a single-row constant capacity schedule; zero new interval trajectories executed',fix='New v2 exporter explicitly replicates the constant schedule, preserves scalar scenario_at comparisons; all failed sources/receipts retained',native_heap_root_cause_proven=False))
print('EXPORT_V2_PREPARED')
