function rep=replay_configs(e,nReplay,Tend,outdir)
%REPLAY_CONFIGS Full-window replay of jobs with frozen full raw references.
% Prefer first static/dynamic reference jobs; never substitute missing raw with
% zero error. outdir is optional for backward compatible three-argument calls.
if nargin<2,nReplay=2;end
if nargin<3,Tend=6;end
if nargin<4,outdir='';end
assert(isscalar(nReplay)&&isfinite(nReplay)&&nReplay>=1&&nReplay==floor(nReplay),...
    'repro:replayBudget','nReplay must be a positive integer.');
assert(isscalar(Tend)&&isfinite(Tend)&&Tend>0,'repro:replayDuration','Tend must be positive and finite.');
outdir=char(outdir);if ~isempty(outdir)&&~isfolder(outdir),mkdir(outdir);end
rows=struct('label',{},'job_index',{},'method_id',{},'status',{},'state_err',{},'tau_err',{},...
    'time_err',{},'angle_metric_err',{},'share_metric_err',{},'duration_s',{},...
    'reference_duration_s',{},'finite',{},'config_ok',{},'time_grid_ok',{},'duration_ok',{},...
    'state_ok',{},'tau_ok',{},'metrics_ok',{},'pass',{},'raw_path',{},'reference_path',{},...
    'exception_id',{},'exception_message',{});
checks=struct('name',{},'pass',{},'value',{},'criterion',{});
rep=struct('ok',false,'status','NOT_VERIFIED','max_state_err',NaN,'rows',rows,...
    'checks',checks,'requested_replays',nReplay,'selected_indices',[],'outdir',outdir);
available=[];
if isfield(e,'traceIndices')&&isfield(e,'jobs')&&isfield(e,'labels')
    available=sort(e.traceIndices(:)');
    assert(numel(unique(available))==numel(available)&&all(available>=1)&&...
        all(available==floor(available))&&all(available<=numel(e.jobs))&&...
        numel(e.labels)==numel(e.jobs),'repro:replayReferenceIdentity','Trace/job indices or labels are invalid.');
end
preferred=[];
for id={'static_capacity_ladrc','dynamic_capacity_ladrc'}
    for j=available
        if strcmp(e.jobs{j}.method_id,id{1}),preferred(end+1)=j;break;end %#ok<AGROW>
    end
end
ordered=[preferred available(~ismember(available,preferred))];
selected=ordered(1:min(nReplay,numel(ordered)));rep.selected_indices=selected;
checks(end+1)=struct('name','replay_requested_reference_budget','pass',numel(selected)==nReplay,...
    'value',numel(selected),'criterion','every requested replay has a predeclared frozen raw reference index');
if nReplay>=2
    both=numel(preferred)==2&&all(ismember(preferred,selected));
    checks(end+1)=struct('name','replay_static_dynamic_first_samples','pass',both,'value',double(both),...
        'criterion','first saved static and dynamic jobs selected without ranking metrics');
end
for k=1:numel(selected)
    index=selected(k);cfg=e.jobs{index};label=char(e.labels{index});
    row=struct('label',label,'job_index',index,'method_id',cfg.method_id,'status','RUNNING',...
        'state_err',NaN,'tau_err',NaN,'time_err',NaN,'angle_metric_err',NaN,'share_metric_err',NaN,...
        'duration_s',NaN,'reference_duration_s',NaN,'finite',false,'config_ok',false,...
        'time_grid_ok',false,'duration_ok',false,'state_ok',false,'tau_ok',false,'metrics_ok',false,...
        'pass',false,'raw_path','','reference_path','','exception_id','','exception_message','');
    pos=find(e.traceIndices==index,1);rOld=[];
    if isfield(e,'trajectories')&&pos<=numel(e.trajectories),rOld=e.trajectories{pos};end
    if isfield(e,'plan')&&isfield(e.plan,'trajectoryPaths')&&pos<=numel(e.plan.trajectoryPaths)
        row.reference_path=e.plan.trajectoryPaths{pos};
    end
    stem=sprintf('job_%06d',index);
    if ~isempty(outdir)
        row.raw_path=fullfile(outdir,[stem '_raw.mat']);
        assert(~isfile(row.raw_path)&&~isfile(fullfile(outdir,[stem '_check.mat'])),...
            'repro:replayOverwrite','Replay output already exists; use a fresh result directory.');
        save(fullfile(outdir,[stem '_config.mat']),'cfg','label','index','Tend','-v7');
    end
    rows(end+1)=row;persist_rows(); %#ok<AGROW>
    fprintf('REPLAY_START %s job=%d requested_Tend=%.9g s\n',label,index,Tend);
    try
        if isempty(rOld)||~isstruct(rOld)||~all(isfield(rOld,{'t','x','tau','cfg'}))
            comparison=paper.compare_replay([],rOld,cfg,Tend,[],[]);
        else
            rNew=pitch.simulate(cfg);
            % Preserve regenerated raw before metrics/comparison can throw.
            if ~isempty(outdir),save(row.raw_path,'rNew','cfg','index','label','Tend','-v7');end
            mNew=study.evaluate(rNew);mOld=study.evaluate(rOld);
            comparison=paper.compare_replay(rNew,rOld,cfg,Tend,mNew,mOld);
        end
        keys={'status','state_err','tau_err','time_err','angle_metric_err','share_metric_err',...
            'duration_s','reference_duration_s','finite','config_ok','time_grid_ok','duration_ok',...
            'state_ok','tau_ok','metrics_ok'};
        for j=1:numel(keys),row.(keys{j})=comparison.(keys{j});end
        row.pass=comparison.ok;
        part=comparison.checks;
        for j=1:numel(part),part(j).name=[stem '_' part(j).name];end
        checks=[checks part]; %#ok<AGROW>
        if ~isempty(outdir),save(fullfile(outdir,[stem '_check.mat']),'row','comparison','-v7');end
    catch ME
        row.status='ERROR';row.pass=false;row.exception_id=ME.identifier;row.exception_message=ME.message;
        checks(end+1)=struct('name',[stem '_completed_without_exception'],'pass',false,'value',NaN,...
            'criterion','simulation, raw persistence, independent evaluation and comparison complete'); %#ok<AGROW>
        if ~isempty(outdir)
            exceptionReport=getReport(ME,'extended','hyperlinks','off'); %#ok<NASGU>
            save(fullfile(outdir,[stem '_check.mat']),'row','exceptionReport','-v7');
            repro.write_text(fullfile(outdir,[stem '_EXCEPTION.txt']),exceptionReport);
        end
    end
    rows(end)=row;persist_rows();
    fprintf('REPLAY_END %s status=%s state=%.12g tau=%.12g angle=%.12g share=%.12g\n',...
        label,row.status,row.state_err,row.tau_err,row.angle_metric_err,row.share_metric_err);
    clear rNew rOld mNew mOld comparison part ME;
end
rep.rows=rows;rep.checks=checks;
finiteErrors=[rows.state_err];finiteErrors=finiteErrors(isfinite(finiteErrors));
% Aggregate error is also unverifiable if any requested row lacks measurement.
if numel(rows)==nReplay&&numel(finiteErrors)==nReplay,rep.max_state_err=max(finiteErrors);end
rep.ok=numel(rows)==nReplay&&~isempty(rows)&&all([rows.pass])&&all([checks.pass]);
if rep.ok
    rep.status='PASS';
elseif numel(rows)<nReplay||any(strcmp({rows.status},'NOT_VERIFIED'))
    rep.status='NOT_VERIFIED';
else
    rep.status='FAIL';
end
if ~isempty(outdir)
    save(fullfile(outdir,'replay_summary.mat'),'rep','-v7');
    writetable(struct2table(checks),fullfile(outdir,'replay_gate_checks.csv'));
end
    function persist_rows()
        if ~isempty(outdir)
            writetable(struct2table(rows,'AsArray',true),fullfile(outdir,'replay_checks.csv'));
        end
    end
end
