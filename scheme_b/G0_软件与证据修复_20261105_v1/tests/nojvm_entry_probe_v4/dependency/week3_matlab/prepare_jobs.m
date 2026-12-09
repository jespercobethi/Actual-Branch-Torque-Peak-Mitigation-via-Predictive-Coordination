function prepare_jobs()
root=bweek3.setup();protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));
cal=bweek3.make_jobs(root,'calibration');val=bweek3.make_jobs(root,'validation');dev=bweek3.make_jobs(root,'development');
assert(isempty(intersect(cellfun(@(c)c.sample.seed,cal),cellfun(@(c)c.sample.seed,val))));
assert(isempty(intersect(cellfun(@(c)c.measurement.seed,cal),cellfun(@(c)c.measurement.seed,val))));
calTasks={};mainTasks={};rows={};
for k=1:numel(cal)
 c=cal{k};calTasks{end+1}=task(numel(calTasks)+1,c,'window_cost',80000);
 rows{end+1}=manifest(c);
end
for group={dev,val}
 jobs=group{1};
 for k=1:numel(jobs)
  c=jobs{k};rows{end+1}=manifest(c);
  for v=1:numel(protocol.variants)
   mainTasks{end+1}=task(numel(mainTasks)+1,c,protocol.variants{v},80000);
  end
 end
end
for k=1:numel(protocol.sensitivity_cases)
 label=protocol.sensitivity_cases{k};idx=find(cellfun(@(c)strcmp(c.b_case_id,label),dev),1);c=dev{idx};
 c.w3_split='sensitivity';c.w3_eval_limit_Nm=60000;
 for v=1:numel(protocol.sensitivity_variants)
  mainTasks{end+1}=task(numel(mainTasks)+1,c,protocol.sensitivity_variants{v},60000);
 end
end
save(fullfile(root,'config/prepared_jobs.mat'),'calTasks','mainTasks','protocol','-v7');
writetable(struct2table([rows{:}]),fullfile(root,'config/sample_manifest.csv'));
bweek2.write_json(fullfile(root,'config/job_counts.json'),struct('calibration',numel(calTasks),'main',numel(mainTasks),'development_cases',numel(dev),'validation_cases',numel(val),'seeds_disjoint',true));
fprintf('JOBS_READY calibration=%d main=%d\n',numel(calTasks),numel(mainTasks));
end
function r=task(id,c,v,L)
c.w3_eval_limit_Nm=L;r=struct('id',id,'cfg',c,'variant',v,'label',[c.w3_split '_' c.b_case_id '__' v]);
end
function r=manifest(c)
r=struct('case_id',c.b_case_id,'split',c.w3_split,'class',c.sample.class,'plant_seed',c.sample.seed,...
 'noise_seed',c.measurement.seed,'source_index',c.b_source_index,'reference_start',c.scenario.reference_start,...
 'load_first_time',c.scenario.load_schedule(2,1),'Tend',c.numerics.Tend);
end

