function export_config_inventory()
out=fileparts(fileparts(mfilename('fullpath')));root=fileparts(out);records={};
runs=readtable(fullfile(out,'01_总台账/运行索引_398条.csv'),'TextType','string','Delimiter',',','Encoding','UTF-8','VariableNamingRule','preserve');
w2=load(fullfile(root,'week2_20261025_v1/results/closed_loop_v1/jobs.mat'));
w31=load(fullfile(root,'week3_20261026_v1/config/prepared_jobs.mat'));
w32=load(fullfile(root,'week3_20261026_v2/config/prepared_jobs.mat'));
sens=load(fullfile(root,'week3_20261026_v2/config/sensitivity_repair_jobs.mat'));
w4=load(fullfile(root,'week4_20261026_v1/config/prepared_jobs.mat'));
for i=1:height(runs)
 version=char(runs.version(i));stage=char(runs.stage(i));label=char(runs.label(i));caseid=char(runs.case_id(i));
 if strcmp(version,'W2')
  ix=find(cellfun(@(c)strcmp(c.b_case_id,caseid),w2.jobs));assert(numel(ix)==1);cfg=w2.jobs{ix};
 else
  if strcmp(version,'W3v1'),tasks=w31.mainTasks;if strcmp(stage,'calibration'),tasks=w31.calTasks;end
  elseif strcmp(version,'W3v2'),tasks=w32.mainTasks;if strcmp(stage,'sensitivity_repair'),tasks=sens.tasks;end
  else,tasks=w4.stages.(stage);end
  ix=find(cellfun(@(q)strcmp(q.label,label),tasks));assert(numel(ix)==1);cfg=tasks{ix}.cfg;
 end
 records{end+1}=struct('run_id',char(runs.run_id(i)),'case_id',caseid,'version',version,'cfg',cfg);
end
legacy=load('D:/Three motors journal/results/s6_formal_20261008_153032_765/paired_configs.mat');
for i=1:numel(legacy.jobs)
 cfg=legacy.jobs{i};
 if ismember(cfg.method_id,{'static_capacity_ladrc','dynamic_capacity_ladrc'})
  method=4;if strcmp(cfg.method_id,'dynamic_capacity_ladrc'),method=5;end
  label=sprintf('test_s%03d_m%d',cfg.sample.index,method);
  records{end+1}=struct('run_id',['LEGACY::' label],'case_id',cfg.scenario.name,'version','LEGACY','cfg',cfg);
 end
end
assert(numel(records)==798);
fid=fopen(fullfile(out,'05_核验与复现/config_inventory.json'),'w','n','UTF-8');assert(fid>0);fprintf(fid,'%s',jsonencode(records));fclose(fid);
fprintf('CONFIG_INVENTORY_EXPORTED records=%d new=%d legacy=%d\n',numel(records),height(runs),numel(records)-height(runs));
end
