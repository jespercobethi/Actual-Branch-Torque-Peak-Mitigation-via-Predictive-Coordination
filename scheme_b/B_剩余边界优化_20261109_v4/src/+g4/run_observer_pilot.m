function run_observer_pilot()
root=setup_g1();addpath(fullfile(root,'native/bin'));cd(root);
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');cases={'S001','S005','S009','S013','V039','V067'};
for util=[45 50 60 70]
 tag=sprintf('observer_%02d',util);p=jsondecode(fileread(fullfile(root,'config',[tag '.json'])));o=g1switch.options(p);
 out=fullfile(root,'results',tag);assert(~isfolder(out));mkdir(out);rows={};
 for i=1:numel(cases)
  id=cases{i};stage='stress';if id(1)=='V',stage='validation';end
  source=fullfile(old,'results',stage,[id '__window_cost.mat']);q=load(source,'r');cfg=q.r.cfg;cfg.w3_split='development';cfg.sample.split='development';
  fprintf('OBSERVER BEGIN %s %s\n',tag,id);clock=tic;r=g1switch.simulate(cfg,'blade_handoff',p.nodes_s,o);row=bweek4.evaluate(r,'blade_handoff',o);row.wall_seconds=toc(clock);
  label=[id '__blade_handoff'];file=fullfile(out,[label '.mat']);save(file,'r','row','-v7');rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('sha256',bweek4.sha256_file(file),'source_reference',source,'baseline_sha256',bweek4.sha256_file(source),'protocol_sha256',bweek4.sha256_file(fullfile(root,'config',[tag '.json']))));
  bweek2.write_json(fullfile(root,'evidence/observer_pilot_progress.json'),struct('tag',tag,'completed_in_tag',i,'current',id));
  fprintf('OBSERVER DONE %s %s peak=%.3f rmse=%.7f reverse=%.5f\n',tag,id,row.tau_peak_Nm,row.angle_rmse_deg,row.reverse_duration_s);
 end
end
end
