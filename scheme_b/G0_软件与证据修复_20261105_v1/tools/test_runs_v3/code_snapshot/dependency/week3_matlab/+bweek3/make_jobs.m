function [jobs,protocol]=make_jobs(root,split)
protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));
d=load(fullfile(root,'config/week2_jobs.mat'),'jobs');old=d.jobs;P=old{1}.controller;
if strcmp(split,'development')
 jobs=cell(1,numel(protocol.development_cases));
 for i=1:numel(jobs)
  label=protocol.development_cases{i};idx=find(cellfun(@(c)strcmp(c.b_case_id,label),old),1);
  cfg=old{idx};cfg.w3_split='development';cfg.w3_eval_limit_Nm=80000;jobs{i}=cfg;
 end
elseif ismember(split,{'calibration','validation'})
 n=protocol.([split '_n']);jobs=cell(1,n);
 for i=1:n,jobs{i}=bweek3.sample(split,i,P);end
else,error('bweek3:split','Unknown split');end
end

