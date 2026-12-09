function e=load_phase(plan,atol,rtol)
%LOAD_PHASE Rebuild rows from submitted atomic MATs, checking config identities.
if nargin<2,atol=1e-9;end;if nargin<3,rtol=1e-10;end
c=load(fullfile(plan.runDir,'paired_configs.mat'),'jobs','labels','N','split');
s=load(fullfile(plan.batchDir,'jobs.mat'),'jobs','labels');
f=load(fullfile(plan.runDir,'frozen_selection.mat'),'ids','methods','selected');
assert(isequal(c.jobs,s.jobs)&&isequal(c.labels,s.labels),'repro:phaseConfigDrift','Paired configs differ from submitted confirmation jobs.');
assert(numel(unique(string(c.labels)))==numel(c.labels),'repro:phaseLabels','Submitted labels must be unique.');
rows=cell(numel(c.jobs),1);configurationOK=true;failureRows=0;
for k=1:numel(c.jobs)
    one=load(plan.rowPaths{k});cfg=c.jobs{k};
    if isfield(one,'job_index')&&isfield(one,'label')
        assert(one.job_index==k&&strcmp(one.label,c.labels{k}),'repro:phaseAtomicIdentity','Atomic job index/label disagreement at %d.',k);
    else
        assert(endsWith(plan.rowPaths{k},'_FAILED.mat')&&isfield(one,'cfg')&&isequal(one.cfg,cfg)&&one.row.numeric_failure,...
            'repro:phaseFailedIdentity','Incomplete row must preserve its exact cfg and explicit numerical failure.');
        failureRows=failureRows+1;
    end
    assert(strcmp(one.row.case_id,cfg.scenario.name)&&strcmp(one.row.method_id,cfg.method_id),...
        'repro:phaseRowConfig','Atomic row/config case or method disagreement at %d.',k);
    m=find(string(f.ids)==string(cfg.method_id));assert(numel(m)==1,'repro:phaseSelectedIdentity','Unknown frozen method ID.');
    configurationOK=configurationOK&&isequal(cfg.controller,f.selected{m})&&strcmp(cfg.method,f.methods{m});
    same=find(cellfun(@(x)strcmp(x.scenario.name,cfg.scenario.name),c.jobs),1);
    configurationOK=configurationOK&&isequal(cfg.plant,c.jobs{same}.plant)&&...
        isequal(cfg.scenario,c.jobs{same}.scenario)&&isequal(cfg.measurement,c.jobs{same}.measurement);
    rows{k}=one.row;
end
T=repro.phase_order(vertcat(rows{:}),plan.ids,plan.caseIDs);
saved=readtable(fullfile(plan.runDir,'paired_metrics.csv'),'Delimiter',',','TextType','string');
saved=repro.phase_order(saved,plan.ids,plan.caseIDs);
checks=repro.compare_tables(T,saved,[plan.label '_atomic_rows_vs_csv'],atol,rtol);
checks(end+1)=struct('name',[plan.label '_frozen_selection_and_paired_configurations'],'pass',configurationOK,...
    'value',double(configurationOK),'criterion','each method uses frozen selected controller; exact submitted config; plant/scenario/noise paired by case_id');
e=struct('rows',T,'table',T,'jobs',{c.jobs},'labels',{c.labels},'checks',checks,...
    'ids',{plan.ids},'caseIDs',plan.caseIDs,'plan',plan,'explicitFailedRows',failureRows);
end
