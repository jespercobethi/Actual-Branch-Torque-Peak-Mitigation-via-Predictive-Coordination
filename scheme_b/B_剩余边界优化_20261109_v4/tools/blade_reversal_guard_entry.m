root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/observer_60.json')));o=g1switch.options(p);
q=load(fullfile(root,'results/observer_60/S001__blade_handoff.mat'),'r');o.guard_gain=0;r=gbrake.simulate(q.r.cfg,'blade_handoff',p.nodes_s,o);
fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
for k=1:numel(fields),assert(isequaln(r.(fields{k}),q.r.(fields{k})),['zero_guard_equivalence:' fields{k}]);end
bweek2.write_json(fullfile(root,'evidence/blade_reversal_guard_zero_equivalence.json'),struct('physical_arrays_exact',14,'outer_steps',6000,'reference','observer_60 original actor'));
protocol=jsondecode(fileread(fullfile(root,'config/blade_reversal_guard_development.json')));old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');cases=cellstr(protocol.pilot_cases);
for j=1:numel(protocol.gains_s_inv)
 o.guard_gain=protocol.gains_s_inv(j);tag=sprintf('blade_guard_%03d',round(100*o.guard_gain));out=fullfile(root,'results',tag);assert(~isfolder(out));mkdir(out);rows={};
 for k=1:numel(cases)
  id=cases{k};stage='stress';if id(1)=='V',stage='validation';end
  q=load(fullfile(old,'results',stage,[id '__window_cost.mat']),'r');cfg=q.r.cfg;cfg.w3_split='development';cfg.sample.split='development';
  fprintf('GUARD BEGIN %s %s\n',tag,id);clock=tic;r=gbrake.simulate(cfg,'blade_handoff',p.nodes_s,o);row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(clock);
  file=fullfile(out,[id '__blade_handoff.mat']);save(file,'r','row','-v7');rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[id '__blade_handoff.DONE.json']),struct('external_hash_pending',true,'source_case',id,'gain_s_inv',o.guard_gain));
  bweek2.write_json(fullfile(root,'evidence/blade_reversal_guard_progress.json'),struct('tag',tag,'case',id,'completed_in_tag',k));
  fprintf('GUARD DONE %s %s peak=%.4f rmse=%.8f min_speed=%.6f\n',tag,id,row.tau_peak_Nm,row.angle_rmse_deg,min(r.beta_dot)*180/pi);
 end
end
