function plan=formal_plan(formalDir,selectionDir)
%FORMAL_PLAN Declare all consumed frozen inputs before rebuilding evidence.
formalDir=char(formalDir);selectionDir=char(selectionDir);
assert(isfile(fullfile(formalDir,'SUCCESS.txt')),'repro:formal','Completed formal evidence is required.');
assert(isfile(fullfile(selectionDir,'SUCCESS.txt')),'repro:selection','Completed S5R selection is required.');
batch=dir(fullfile(formalDir,'batch_paired_*'));batch=batch([batch.isdir]);
assert(numel(batch)==1,'repro:batch','Exactly one frozen paired batch required; ambiguous runs must be supplied separately.');
batchDir=fullfile(batch.folder,batch.name);c=load(fullfile(formalDir,'paired_configs.mat'),'jobs','labels','N','split');
assert(c.N==200&&numel(c.jobs)==1000&&numel(c.labels)==1000&&strcmp(c.split,'test'),...
    'repro:formalScope','This evidence version expects frozen S6 N=200 / five methods; no simulation is launched.');
fixed={'SUCCESS.txt','metadata.json','tests.csv','frozen_selection.mat','paired_configs.mat',...
    'paired_metrics.csv','method_summary.csv','failure_counts.csv','paired_comparisons.csv',...
    'paired_data.mat','source_snapshot.zip','code_manifest.csv','sample_manifest.csv','phase80_90_protocol.md'};
paths=cellfun(@(x)fullfile(formalDir,x),fixed,'UniformOutput',false);
paths=[paths {fullfile(selectionDir,'SUCCESS.txt'),fullfile(selectionDir,'frozen_selection.mat'),...
    fullfile(selectionDir,'selection.csv'),fullfile(selectionDir,'source_snapshot.zip'),...
    fullfile(batchDir,'jobs.mat'),fullfile(batchDir,'code_manifest.csv'),fullfile(batchDir,'source_snapshot.zip')}];
rowPaths=cell(1000,1);
for k=1:1000,rowPaths{k}=fullfile(batchDir,'rows',sprintf('task_%06d.mat',k));end
% First sample in each predeclared class; static and dynamic only. No ranking.
trajectoryIndices=[4 5 9 10 14 15 19 20];trajectoryPaths=cell(size(trajectoryIndices));
for k=1:numel(trajectoryIndices),trajectoryPaths{k}=fullfile(formalDir,[c.labels{trajectoryIndices(k)} '.mat']);end
paths=[paths rowPaths' trajectoryPaths];
plan=struct('formalDir',formalDir,'selectionDir',selectionDir,'batchDir',batchDir,...
    'rowPaths',{rowPaths},'trajectoryPaths',{trajectoryPaths},'trajectoryIndices',trajectoryIndices,'sourcePaths',{paths});
end
