function run_development(tag,cases)
root=setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/protocol_handoff.json')));o=g1switch.options(p);
references=jsondecode(fileread(fullfile(root,'config/development_references.json')));
out=fullfile(root,'results',tag);assert(~isfolder(out),'g1term:overwrite','Fresh development output required');mkdir(out);
rows={};count=0;
for entry=cases(:)'
 caseid=entry{1};ref=references(find(strcmp({references.case_id},caseid),1));
 path=fullfile(root,'results/development_reference',[caseid '__window_cost.mat']);assert(strcmp(bweek4.sha256_file(path),ref.sha256));
 q=load(path,'r');cfg=q.r.cfg;cfg.sample.observed_origin_split=cfg.sample.split;cfg.sample.split='development';cfg.w3_split='development';
 variant=p.selected_variant;label=[caseid '__' variant];
 bweek2.write_json(fullfile(root,'evidence',[tag '_progress.json']),struct('status','RUNNING','current',label,'completed',count));
 fprintf('TERMINAL BEGIN %s\n',label);clock=tic;r=g1switch.simulate(cfg,variant,p.nodes_s,o);
 row=bweek4.evaluate(r,variant,o);row.wall_seconds=toc(clock);row.observer_handoff_updates=sum([r.motion.g1_compensation_blend]>[r.motion.g1_activation]+.001);
 row.source_protocol=p.version;
 partial=fullfile(out,[label '.partial.mat']);final=fullfile(out,[label '.mat']);save(partial,'r','row','-v7');z=load(partial,'row');assert(strcmp(z.row.case_id,caseid));movefile(partial,final);
 count=count+1;rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
 bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('status','COMMITTED','sha256',bweek4.sha256_file(final),'baseline_reference_sha256',ref.sha256,'role','observed development only'));
 fprintf('TERMINAL DONE %s peak=%.3f RMSE=%.8f reverse=%.5f tail=%d term=%d\n',label,row.tau_peak_Nm,row.angle_rmse_deg,row.reverse_duration_s,row.tail_settled_observed,row.observer_handoff_updates);
end
bweek2.write_json(fullfile(root,'evidence',[tag '_progress.json']),struct('status','NUMERICAL_COMPLETE_EXIT_PENDING','completed',count));
end
