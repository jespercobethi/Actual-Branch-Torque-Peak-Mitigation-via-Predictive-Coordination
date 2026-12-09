b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin/msvc3'));addpath(fullfile(root,'native/bin/predictive_v5b2'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/observer_60.json')));o=g1switch.options(p);o.monitor_weight=1;o.guard_gain=0;
q=load(fullfile(root,'results/observer_60/S001__blade_handoff.mat'),'r');r=gpredv5b.simulate(q.r.cfg,'blade_handoff',p.nodes_s,o);
fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
for j=1:numel(fields),assert(isequaln(r.(fields{j}),q.r.(fields{j})),['v5_zero_guard_changed:' fields{j}]);end
bweek2.write_json(fullfile(root,'evidence/predictive_v5_zero_gain_equivalence.json'),struct('exact_physical_arrays',14,'case','S001','original_policy','observer_60'));
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');cases={'S001','S005','S009','S013','V039','V067'};
for gain=[.5 1]
 o.guard_gain=gain;tag=sprintf('predictive_v5_%03d',round(100*gain));out=fullfile(root,'results',tag);assert(~isfolder(out));mkdir(out);rows={};
 for k=1:numel(cases)
  id=cases{k};stage='stress';if id(1)=='V',stage='validation';end
  q=load(fullfile(old,'results',stage,[id '__window_cost.mat']),'r');cfg=q.r.cfg;cfg.w3_split='development_predictive_v5';cfg.sample.split='development_predictive_v5';
  fprintf('V5_PILOT BEGIN %s %s\n',tag,id);r=gpredv5b.simulate(cfg,'blade_handoff',p.nodes_s,o);r.b_variant=tag;r.v5_guard_gain=gain;r.v5_policy_id='causal30ms_velocity_projection';row=bweek4.evaluate(r,tag,o);
  save(fullfile(out,[id '__' tag '.mat']),'r','row','-v7');rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(root,'evidence/predictive_v5_pilot_progress.json'),struct('tag',tag,'case',id,'completed_in_tag',k));fprintf('V5_PILOT DONE %s %s peak=%.4f RMSE=%.8f minspeed=%.5f\n',tag,id,row.tau_peak_Nm,row.angle_rmse_deg,min(r.beta_dot)*180/pi);
 end
end
