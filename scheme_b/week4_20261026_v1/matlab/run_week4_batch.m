function run_week4_batch(stage,worker,nworkers,last_id)
if nargin<2,worker=1;end;if nargin<3,nworkers=1;end;if nargin<4,last_id=Inf;end
root=bweek4.setup();z=load(fullfile(root,'config/prepared_jobs.mat'));tasks=z.stages.(stage);h=z.protocol.nodes_s(:)';
out=fullfile(root,'results',stage);if ~isfolder(out),mkdir(out);end;clock=tic;
for k=1:min(numel(tasks),last_id)
 if mod(k-1,nworkers)~=worker-1,continue;end
 q=tasks{k};done=fullfile(out,[q.label '_DONE.json']);failed=fullfile(out,[q.label '_FAILED.json']);
 if isfile(done)||isfile(failed),continue;end
 fprintf('START %s worker=%d %d/%d %s\n',stage,worker,k,numel(tasks),q.label);
 try
  o=bweek4.options(root,q.variant,q.cfg);timer=tic;r=bweek4.simulate(q.cfg,q.variant,h,o);wall=toc(timer);row=bweek4.evaluate(r,q.variant,o);row.wall_seconds=wall;row.task_id=k;
  regression=struct('applicable',false);
  if strcmp(stage,'observed_baselines')
   mapped='window_cost';if strcmp(q.variant,'govern_full'),mapped='govern_empirical';end
   oldroot=z.protocol.week3_root;
   if startsWith(q.cfg.b_case_id,'R')&&strcmp(mapped,'window_cost'),oldroot=strrep(oldroot,'week3_20261026_v2','week3_20261026_v1');end
   a=load(fullfile(oldroot,'results/main',[q.cfg.w4_old_prefix '_' q.cfg.b_case_id '__' mapped '.mat']),'r');
   regression=struct('applicable',true,'state_difference',max(abs(r.x(:)-a.r.x(:))),'tau_difference_Nm',max(abs(r.tau(:)-a.r.tau(:))));
   assert(regression.state_difference<1e-8&&regression.tau_difference_Nm<1e-6,'bweek4:regression','Frozen baseline changed');
  elseif strcmp(q.variant,'shadow')
   a=load(fullfile(root,'results/observed_baselines',['observed_' q.cfg.b_case_id '__window_cost.mat']),'r');
   regression=struct('applicable',true,'state_difference',max(abs(r.x(:)-a.r.x(:))),'tau_difference_Nm',max(abs(r.tau(:)-a.r.tau(:))));
   assert(regression.state_difference<1e-8&&regression.tau_difference_Nm<1e-6,'bweek4:shadow','Shadow intervention changed baseline');
  end
  tmp=fullfile(out,[q.label '.partial.mat']);save(tmp,'r','row','regression','-v7');movefile(tmp,fullfile(out,[q.label '.mat']));
  writetable(struct2table(row),fullfile(out,[q.label '_metrics.csv']));
  bweek2.write_json(done,struct('status','DONE','label',q.label,'wall_seconds',wall,'regression',regression,...
   'numeric_failure_steps',row.numeric_failure_steps,'candidate_numeric_failures',row.candidate_numeric_failures,'legacy_failure',row.legacy_software_failure));
  fprintf('DONE %s peak=%.1f rmse=%.5f admit=%d numeric=%d candidate_fail=%d %.1fs\n',q.label,row.tau_peak_Nm,row.angle_rmse_deg,row.admitted_updates,row.numeric_failure_steps,row.candidate_numeric_failures,wall);
 catch ME
  bweek2.write_json(failed,struct('status','FAILED','identifier',ME.identifier,'message',ME.message,'report',getReport(ME,'extended','hyperlinks','off')));
  fprintf('FAILED %s %s\n',q.label,ME.message);
 end
 assert(toc(clock)<45*60,'bweek4:timeout','Stage exceeded fixed 45 minute budget');
end
fprintf('WORKER_COMPLETE %s %d %.1fs\n',stage,worker,toc(clock));
end
