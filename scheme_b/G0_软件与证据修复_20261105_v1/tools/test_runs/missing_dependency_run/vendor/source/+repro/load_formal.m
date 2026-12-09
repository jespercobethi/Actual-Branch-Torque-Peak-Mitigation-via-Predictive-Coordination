function evidence=load_formal(plan,atol,rtol)
%LOAD_FORMAL Rebuild paired rows from atomic MATs and re-evaluate eight traces.
c=load(fullfile(plan.formalDir,'paired_configs.mat'),'jobs','labels','N','split');
b=load(fullfile(plan.selectionDir,'frozen_selection.mat'),'selected','ids','methods','choices');
f=load(fullfile(plan.formalDir,'frozen_selection.mat'),'selected','ids','methods','choices');
assert(isequal(b,f),'repro:selectionDrift','Formal and S5R frozen selection disagree.');
submitted=load(fullfile(plan.batchDir,'jobs.mat'),'jobs','labels');
assert(isequal(c.jobs,submitted.jobs)&&isequal(c.labels,submitted.labels),'repro:configDrift','Saved formal configurations do not match the submitted batch.');
rows=cell(1000,1);configurationOK=true;
for k=1:1000
    one=load(plan.rowPaths{k},'row','label','job_index');cfg=c.jobs{k};m=mod(k-1,5)+1;
    assert(one.job_index==k&&strcmp(one.label,c.labels{k}),'repro:rowIdentity','Atomic row index/label disagreement at %d.',k);
    assert(strcmp(one.row.case_id,cfg.scenario.name)&&strcmp(one.row.method_id,cfg.method_id),...
        'repro:rowConfig','Atomic row/config identity disagreement at %d.',k);
    configurationOK=configurationOK&&isequal(cfg.controller,b.selected{m})&&strcmp(cfg.method,b.methods{m})&&strcmp(cfg.method_id,b.ids{m});
    first=floor((k-1)/5)*5+1;
    configurationOK=configurationOK&&isequal(cfg.plant,c.jobs{first}.plant)&&isequal(cfg.measurement,c.jobs{first}.measurement)&&isequal(cfg.scenario,c.jobs{first}.scenario);
    rows{k}=one.row;
end
rows=vertcat(rows{:});T=struct2table(rows);saved=readtable(fullfile(plan.formalDir,'paired_metrics.csv'),'Delimiter',',','TextType','string');
checks=repro.compare_tables(T,saved,'atomic_rows_vs_frozen_csv',atol,rtol);
checks(end+1)=struct('name','frozen_selection_and_paired_configurations','pass',configurationOK,'value',double(configurationOK),...
    'criterion','all 1000 configurations use frozen selection; plant/scenario/noise paired identically');
trajectories=cell(1,numel(plan.trajectoryIndices));traceRows=cell(size(trajectories));
for j=1:numel(trajectories)
    index=plan.trajectoryIndices(j);data=load(plan.trajectoryPaths{j},'r');r=data.r;
    assert(isequal(r.cfg,c.jobs{index}),'repro:trajectoryConfig','Raw trajectory does not match frozen config: %s',plan.trajectoryPaths{j});
    remeasured=study.evaluate(r);expected=rows(index);expected=rmfield(expected,'wall_seconds');
    part=repro.compare_tables(struct2table(remeasured),struct2table(expected),sprintf('raw_trace_%06d',index),atol,rtol);
    checks=[checks part];trajectories{j}=r;traceRows{j}=remeasured; %#ok<AGROW>
end
evidence=struct('rows',rows,'table',T,'ids',{b.ids},'selected',{b.selected},'choices',b.choices,...
    'jobs',{c.jobs},'labels',{c.labels},'checks',checks,'trajectories',{trajectories},...
    'traceRows',vertcat(traceRows{:}),'traceIndices',plan.trajectoryIndices,'plan',plan);
end
