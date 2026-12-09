function run_fresh()
root=setup_g1();addpath(fullfile(root,'native/bin'));cd(root);g1final.verify_manifest(root,'evidence/monitor_frozen.json');
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));o=g1switch.options(p);o.monitor_weight=m.weight;
out=fullfile(root,'results/fresh_monitor');assert(~isfolder(out));mkdir(out);rows={};base=coord.case_config('C02');count=0;
for split={'random','stress'}
 name=split{1};n=m.independent_random_tasks;seed=m.independent_random_base;prefix='W';
 if strcmp(name,'stress'),n=m.independent_stress_tasks;seed=m.independent_stress_base;prefix='T';end
 for index=1:n
  cfg=bweek3.sample('validation',index,base.controller,seed);label=sprintf('%s%03d',prefix,index);cfg.b_case_id=label;cfg.scenario.name=label;cfg.sample.split='independent_monitor';cfg.w3_split='independent_monitor';
  if strcmp(name,'stress'),cfg=g1final.stress_case(cfg,index,root);end
  assert(cfg.sample.seed==seed+index&&cfg.measurement.seed==seed*1000+index);
  fprintf('FRESH BEGIN %s\n',label);timer=tic;r=gmon.simulate(cfg,'blade_handoff',p.nodes_s,o);row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(timer);row.monitor_cohort=name;
  file=fullfile(out,[label '__blade_handoff.mat']);save(file,'r','row','-v7');rows{end+1}=row;count=count+1;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(strrep(file,'.mat','.DONE.json'),struct('sha256',bweek4.sha256_file(file),'source_manifest','evidence/monitor_frozen.json','forecast','causal_complementary_monitor'));
  bweek2.write_json(fullfile(root,'evidence/fresh_monitor_progress.json'),struct('status','RUNNING','completed',count,'total',56,'current',label));
  fprintf('FRESH DONE %s peak=%.3f rmse=%.7f tail=%d\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.tail_settled_observed);
 end
end
assert(count==56);g1final.verify_manifest(root,'evidence/monitor_frozen.json');
bweek2.write_json(fullfile(root,'evidence/fresh_monitor_progress.json'),struct('status','ALL56_TRAJECTORIES_COMMITTED','completed',56));
gmon.run_windows();g1final.verify_manifest(root,'evidence/monitor_frozen.json');
end
