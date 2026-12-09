function run_fresh()
root=setup_g1();addpath(fullfile(root,'native/bin/msvc3'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));spec=jsondecode(fileread(fullfile(root,'config/outer_interval_study_protocol.json')));table=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');o=g1switch.options(p);o.monitor_weight=m.weight;
out=fullfile(root,'results/fresh_outer_interval_msvc');assert(~isfolder(out));mkdir(out);rows={};base=coord.case_config('C02');count=0;
for split={'random','stress'}
 name=split{1};n=spec.random_tasks;seed=spec.random_seed_base;prefix='R';
 if strcmp(name,'stress'),n=spec.stress_tasks;seed=spec.stress_seed_base;prefix='Q';end
 for index=1:n
  cfg=bweek3.sample('validation',index,base.controller,seed);label=sprintf('%s%03d',prefix,index);cfg.b_case_id=label;cfg.scenario.name=label;cfg.sample.split='independent_outer_interval';cfg.w3_split='independent_outer_interval';
  if strcmp(name,'stress'),cfg=g1final.stress_case(cfg,index,root);end
  assert(cfg.sample.seed==seed+index&&cfg.measurement.seed==seed*1000+index);
  fprintf('FRESH BEGIN %s\n',label);timer=tic;r=gmonmsvc.simulate(cfg,'blade_handoff',p.nodes_s,o);for mi=1:numel(r.motion),[lo,hi]=gbounds.forecast_intervals(r.motion(mi).b_node_predictions,r.motion(mi).g4_monitor_predictions,r.motion(mi).w4_context,table.c);r.motion(mi).g4_outer_lower_Nm=lo;r.motion(mi).g4_outer_upper_Nm=hi;end;row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(timer);row.monitor_cohort=name;
  file=fullfile(out,[label '__blade_handoff.mat']);save(file,'r','row','-v7');rows{end+1}=row;count=count+1;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(strrep(file,'.mat','.DONE.json'),struct('external_hash_pending',true,'source_manifest','evidence/msvc_combined_source_freeze.json','forecast','causal_complementary_monitor'));
  bweek2.write_json(fullfile(root,'evidence/outer_interval_msvc_progress.json'),struct('status','RUNNING','completed',count,'total',40,'current',label));
  fprintf('FRESH DONE %s peak=%.3f rmse=%.7f tail=%d\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.tail_settled_observed);
 end
end
assert(count==40);
bweek2.write_json(fullfile(root,'evidence/outer_interval_msvc_progress.json'),struct('status','ALL40_TRAJECTORIES_COMMITTED','completed',40));
gboundsmsvc.run_windows();
end
