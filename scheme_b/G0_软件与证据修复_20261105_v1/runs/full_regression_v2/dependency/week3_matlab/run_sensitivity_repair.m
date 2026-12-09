function run_sensitivity_repair()
% Additional verification of the unchanged v1 60k fixed-sum cases after LP repair.
root=bweek3.setup();p=jsondecode(fileread(fullfile(root,'config/protocol.json')));a=load(fullfile(p.v1_root,'config/prepared_jobs.mat'));
tasks=a.mainTasks(cellfun(@(q)strcmp(q.variant,'recover60'),a.mainTasks));assert(numel(tasks)==2);
snapshot=fullfile(root,'config/sensitivity_repair_jobs.mat');
if ~isfile(snapshot),save(snapshot,'tasks','-v7');end
bweek2.write_json(fullfile(root,'config/sensitivity_repair_addendum.json'),struct(...
 'reason','One v1 recover60 numerical fallback was identified in final aggregation. Rerun both originally specified fixed-sum sensitivity cases under frozen v2 solver, without tuning.',...
 'new_trajectories',2,'source',p.v1_root,'limits_or_gains_changed',false));
out=fullfile(root,'results/sensitivity_repair');if ~isfolder(out),mkdir(out);end
for k=1:2
 q=tasks{k};done=fullfile(out,[q.label '_DONE.json']);failed=fullfile(out,[q.label '_FAILED.json']);
 if isfile(done)||isfile(failed),continue;end
 try
  opt=bweek3.options(root,q.variant);timer=tic;r=bweek3.simulate(q.cfg,q.variant,p.nodes_s(:)',opt);wall=toc(timer);
  row=bweek3.evaluate(r,q.variant,opt);row.wall_seconds=wall;row.task_id=k;regression=struct('applicable',false);
  save(fullfile(out,[q.label '.mat']),'r','row','regression','-v7');writetable(struct2table(row),fullfile(out,[q.label '_metrics.csv']));
  bweek2.write_json(done,struct('status','DONE','label',q.label,'numeric_failure_steps',row.numeric_failure_steps,'legacy_failure',row.legacy_software_failure,'wall_seconds',wall));
  fprintf('SENSITIVITY_REPAIR %s numeric=%d peak=%.3f\n',q.label,row.numeric_failure_steps,row.tau_peak_Nm);
 catch ME
  bweek2.write_json(failed,struct('status','FAILED','message',ME.message,'report',getReport(ME,'extended','hyperlinks','off')));
 end
end
end
