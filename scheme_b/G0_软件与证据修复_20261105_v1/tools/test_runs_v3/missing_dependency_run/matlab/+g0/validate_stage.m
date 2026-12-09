function validate_stage(root,stage)
z=load(fullfile(root,'config/prepared_jobs.mat'));tasks=z.stages.(stage);out=fullfile(root,'results',stage);
for k=1:numel(tasks)
 q=tasks{k};a=g0.artifacts(out,q.label,'trajectory');assert(isfile(a.done),'g0:incomplete','Missing DONE: %s',q.label);assert(g0.task_ready(root,out,q.label,'trajectory'));
end
assert(numel(dir(fullfile(out,'*_DONE.json')))==numel(tasks),'g0:duplicate','Unexpected task labels');assert(isempty(dir(fullfile(out,'*_FAILED.json'))),'g0:failed','Failed task present');
fprintf('STAGE_VERIFIED %s %d\n',stage,numel(tasks));
end
