root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');q=load(fullfile(old,'results/validation/V039__blade_handoff.mat'),'r');
o.fusion_weight=0;r=galloc.simulate(q.r.cfg,'blade_handoff',p.nodes_s,o);
fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
for k=1:numel(fields),assert(isequaln(r.(fields{k}),q.r.(fields{k})),['zero_weight_equivalence:' fields{k}]);end
bweek2.write_json(fullfile(root,'evidence/fused_allocator_zero_weight_equivalence.json'),struct('physical_arrays_exact',numel(fields),'outer_steps',6000,'scope','lambda0 reproduces frozen actor; not validation of changed controller'));
protocol=jsondecode(fileread(fullfile(root,'config/fused_allocator_development.json')));
cases=cellstr(protocol.pilot_cases);weights=protocol.weights;
for j=1:numel(weights)
 o.fusion_weight=weights(j);tag=sprintf('fused_allocator_%03d',round(100*weights(j)));out=fullfile(root,'results',tag);assert(~isfolder(out));mkdir(out);rows={};
 for k=1:numel(cases)
  id=cases{k};stage='stress';if id(1)=='V',stage='validation';end
  source=fullfile(old,'results',stage,[id '__window_cost.mat']);q=load(source,'r');cfg=q.r.cfg;cfg.w3_split='development';cfg.sample.split='development';
  fprintf('FUSED BEGIN %s %s\n',tag,id);clock=tic;r=galloc.simulate(cfg,'blade_handoff',p.nodes_s,o);row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(clock);
  file=fullfile(out,[id '__blade_handoff.mat']);save(file,'r','row','-v7');rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[id '__blade_handoff.DONE.json']),struct('sha256',bweek4.sha256_file(file),'source_reference',source,'baseline_sha256',bweek4.sha256_file(source),'protocol_sha256',bweek4.sha256_file(fullfile(root,'config/fused_allocator_development.json'))));
  bweek2.write_json(fullfile(root,'evidence/fused_allocator_progress.json'),struct('tag',tag,'completed_in_tag',k,'case',id));
  fprintf('FUSED DONE %s %s peak=%.5f rmse=%.8f min_speed=%.6f\n',tag,id,row.tau_peak_Nm,row.angle_rmse_deg,min(r.beta_dot)*180/pi);
 end
end
