function run_pilot()
root=setup_g1();addpath(fullfile(root,'native/bin'));cd(root);
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
cases={'S001','S005','S009','S013','V039','V067'};
for name={'release','deficit025','deficit05','deficit10'}
 tag=name{1};p=jsondecode(fileread(fullfile(root,'config',['pilot_' tag '.json'])));o=g4.options(p);
 out=fullfile(root,'results',['pilot_' tag]);assert(~isfolder(out));mkdir(out);rows={};
 for i=1:numel(cases)
  id=cases{i};stage='stress';if id(1)=='V',stage='validation';end
  source=fullfile(old,'results',stage,[id '__window_cost.mat']);q=load(source,'r');cfg=q.r.cfg;
  cfg.w3_split='development';cfg.sample.split='development';
  fprintf('PILOT BEGIN %s %s\n',tag,id);clock=tic;r=g4.simulate(cfg,'modal_credit',p.nodes_s,o);row=bweek4.evaluate(r,'modal_credit',o);row.wall_seconds=toc(clock);
  label=[id '__modal_credit'];file=fullfile(out,[label '.mat']);save(file,'r','row','-v7');
  rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
  bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('sha256',bweek4.sha256_file(file),'source_reference',source,'baseline_sha256',bweek4.sha256_file(source),'protocol_sha256',bweek4.sha256_file(fullfile(root,'config',['pilot_' tag '.json']))));
  bweek2.write_json(fullfile(root,'evidence/pilot_progress.json'),struct('tag',tag,'completed_in_tag',i,'current',id));
  fprintf('PILOT DONE %s %s peak=%.4f rmse=%.7f reverse=%.5f\n',tag,id,row.tau_peak_Nm,row.angle_rmse_deg,row.reverse_duration_s);
 end
end
end
