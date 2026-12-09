function run_week3_batch(stage,worker,nworkers,last_id)
if nargin<2,worker=1;end
if nargin<3,nworkers=1;end
if nargin<4,last_id=Inf;end
root=bweek3.setup();a=load(fullfile(root,'config/prepared_jobs.mat'));p=a.protocol;h=p.nodes_s(:)';
if strcmp(stage,'calibration'),tasks=a.calTasks;elseif strcmp(stage,'main'),tasks=a.mainTasks;else,error('bweek3:stage','Unknown stage');end
out=fullfile(root,'results',stage);if ~isfolder(out),mkdir(out);end
clock=tic;
for k=1:min(numel(tasks),last_id)
 if mod(k-1,nworkers)~=worker-1,continue;end
 job=tasks{k};cfg=job.cfg;v=job.variant;label=job.label;
 done=fullfile(out,[label '_DONE.json']);failed=fullfile(out,[label '_FAILED.json']);
 if isfile(done)||isfile(failed),fprintf('SKIP %s\n',label);continue;end
 fprintf('START worker=%d task=%d/%d %s\n',worker,k,numel(tasks),label);
 try
  opt=bweek3.options(root,v);timer=tic;r=bweek3.simulate(cfg,v,h,opt);wall=toc(timer);
  row=bweek3.evaluate(r,v,opt);row.wall_seconds=wall;row.task_id=k;
  assert(isequal(r.b_nodes_s(:),h(:)),'bweek3:nodes','Node metadata was overwritten');
  logerr=NaN;
  if strcmp(v,'terminal_frozen')
   x=cat(3,r.motion.b_node_predictions);logerr=max(abs(squeeze(x(:,end,:))'-vertcat(r.motion.tau_prediction)),[],'all');
   assert(logerr<1e-6,'bweek3:diagnostic','Terminal node log does not match legacy prediction');
  end
  regression=struct('applicable',false);
  if ismember(cfg.w3_split,{'development','sensitivity'})&&ismember(v,{'terminal_frozen','window_cost','w2_peak80','w2_peak60'})
   mapped=v;if strcmp(v,'w2_peak80'),mapped='peak_nom_80k';end
   if strcmp(v,'w2_peak60'),mapped='peak_nom_60k';end
   old=bweek2.load_trace(fullfile(p.week2_root,'results/closed_loop_v1',[cfg.b_case_id '__' mapped '.mat']));
   regression=struct('applicable',true,'max_state_difference',max(abs(r.x(:)-old.x(:))),...
    'max_tau_difference_Nm',max(abs(r.tau(:)-old.tau(:))),'diagnostic_logging_corrected',true);
   regression.passed=regression.max_state_difference<1e-7&&regression.max_tau_difference_Nm<1e-5;
   assert(regression.passed,'bweek3:regression','Baseline trajectory changed');
  end
  tmp=fullfile(out,[label '.partial.mat']);save(tmp,'r','row','regression','-v7');movefile(tmp,fullfile(out,[label '.mat']));
  writetable(struct2table(row),fullfile(out,[label '_metrics.csv']));
  receipt=struct('status','DONE','task',k,'label',label,'worker',worker,'wall_seconds',wall,...
   'regression',regression,'terminal_prediction_log_error_Nm',logerr,'legacy_failure',row.legacy_software_failure,...
   'numeric_failure_steps',row.numeric_failure_steps,'slack_peak_Nm',row.max_uniform_slack_Nm,...
   'governance_steps',row.total_governance_steps);
  bweek2.write_json(done,receipt);
  fprintf('DONE %d %s %.1fs peak=%.1f rawRMSE=%.5f slack=%.1f gov=%d numeric=%d\n',...
   k,label,wall,row.tau_peak_Nm,row.angle_rmse_deg,row.max_uniform_slack_Nm,row.total_governance_steps,row.numeric_failure_steps);
 catch ME
  receipt=struct('status','FAILED','task',k,'label',label,'identifier',ME.identifier,'message',ME.message,...
   'report',getReport(ME,'extended','hyperlinks','off'));
  bweek2.write_json(failed,receipt);fprintf('FAILED %s: %s\n',label,ME.message);
 end
 bweek2.write_json(fullfile(out,sprintf('worker_%d_progress.json',worker)),struct('last_task',k,'elapsed',toc(clock)));
end
fprintf('WORKER_COMPLETE %s %d %.1fs\n',stage,worker,toc(clock));
end

