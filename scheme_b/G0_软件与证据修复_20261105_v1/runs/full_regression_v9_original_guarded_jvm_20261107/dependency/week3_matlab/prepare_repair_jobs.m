function prepare_repair_jobs()
root=bweek3.setup();protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));
old=load(fullfile(protocol.v1_root,'config/prepared_jobs.mat'));mainTasks={};calTasks={};meta={};
for k=1:numel(old.mainTasks)
 q=old.mainTasks{k};if ~startsWith(q.variant,'govern'),continue;end
 if strcmp(q.cfg.w3_split,'validation'),q.cfg.w3_split='observed_validation_replay';end
 q.label=[q.cfg.w3_split '_' q.cfg.b_case_id '__' q.variant];q.id=numel(mainTasks)+1;mainTasks{end+1}=q;
end
P=old.calTasks{1}.cfg.controller;
for i=1:8
 cfg=bweek3.sample('validation',i,P,protocol.fresh_validation_seed_base);label=sprintf('W%03d',i);
 cfg.b_case_id=label;cfg.scenario.name=label;cfg.w3_split='validation_fresh';cfg.sample.split='validation_fresh';
 for v=protocol.variants(:)'
  q=struct('id',numel(mainTasks)+1,'cfg',cfg,'variant',v{1},'label',[cfg.w3_split '_' label '__' v{1}]);mainTasks{end+1}=q;
 end
 meta{end+1}=struct('case_id',label,'split',cfg.w3_split,'class',cfg.sample.class,'plant_seed',cfg.sample.seed,...
  'noise_seed',cfg.measurement.seed,'reference_start',cfg.scenario.reference_start,'load_first_time',cfg.scenario.load_schedule(2,1));
end
assert(numel(mainTasks)==82);
save(fullfile(root,'config/prepared_jobs.mat'),'mainTasks','calTasks','protocol','-v7');
writetable(struct2table([meta{:}]),fullfile(root,'config/fresh_sample_manifest.csv'));
bweek2.write_json(fullfile(root,'config/job_counts.json'),struct('governed_replays',26,'fresh_validation',56,'main',82,'calibration_reused_from_v1',8));
fprintf('REPAIR_JOBS_READY %d\n',numel(mainTasks));
end
