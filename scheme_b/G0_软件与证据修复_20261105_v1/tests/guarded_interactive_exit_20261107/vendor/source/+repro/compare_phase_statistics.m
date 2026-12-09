function checks=compare_phase_statistics(summary,plan,atol,rtol)
%COMPARE_PHASE_STATISTICS Compare all original columns after identity alignment.
% Legacy Phase94 dynamicMethod/comparatorMethod and Phase95 simpler schemas
% are projections of the enhanced common statistics, never position guesses.
if nargin<3,atol=1e-9;end;if nargin<4,rtol=1e-10;end
checks=struct('name',{},'pass',{},'value',{},'criterion',{});
for key={'method_summary','failure_counts','paired_comparisons'}
    name=key{1};path=fullfile(plan.runDir,[name '.csv']);
    if ~isfile(path)
        assert(strcmp(plan.label,'phase95')&&strcmp(name,'failure_counts'),'repro:phaseFrozenStatistics','Missing frozen reference %s.',path);
        continue; % Phase95 originally had no failure-count CSV; rebuilt now.
    end
    reference=readtable(path,'Delimiter',',','TextType','string');actual=summary.(name);
    [projected,aligned]=project(actual,reference,name);
    checks=[checks repro.compare_tables(projected,aligned,[plan.label '_frozen_' name],atol,rtol)]; %#ok<AGROW>
end
meta=jsondecode(fileread(fullfile(plan.runDir,'metadata.json')));
checks(end+1)=check([plan.label '_metadata_seed_and_N'],isfield(meta,'bootstrap_seed')&&meta.bootstrap_seed==plan.seed&&meta.paired_N==plan.N,...
    plan.seed,'original metadata seed and paired_N match explicit phase protocol');
if isfield(meta,'ids')
    checks(end+1)=check([plan.label '_metadata_method_identities'],isequal(sort(string(meta.ids(:))),sort(string(plan.ids(:)))),...
        numel(meta.ids),'metadata method identities match explicit phase definitions');
end
saved=load(fullfile(plan.runDir,'paired_data.mat'));
assert(isfield(saved,'values')&&isfield(saved,'ids')&&isfield(saved,'metrics'),'repro:phaseFrozenData','Frozen paired data requires values/method IDs/metrics.');
assert(isequal(sort(string(saved.ids(:))),sort(string(summary.ids(:))))&&...
    isequal(sort(string(saved.metrics(:))),sort(string(summary.metrics(:)))),...
    'repro:phaseFrozenDataIdentity','Frozen paired-data method and metric identities must match the declared phase.');
mi=zeros(1,numel(saved.ids));for k=1:numel(mi),mi(k)=find(strcmp(summary.ids,saved.ids{k}));end
pi=zeros(1,numel(saved.metrics));for k=1:numel(pi),pi(k)=find(strcmp(summary.metrics,saved.metrics{k}));end
ci=1:plan.N;
if isfield(saved,'sample_ids')
    assert(numel(saved.sample_ids)==plan.N&&numel(unique(string(saved.sample_ids)))==plan.N,...
        'repro:phaseFrozenCaseIdentity','Frozen paired-data sample IDs must be unique and have full N.');
    for k=1:plan.N
        hit=find(string(summary.caseIDs)==string(saved.sample_ids(k)));
        assert(numel(hit)==1,'repro:phaseFrozenCaseIdentity','Paired data has an undeclared case ID.');ci(k)=hit;
    end
end
a=summary.values(ci,mi,pi);b=saved.values;
[pass,err]=numeric(a,b,atol,rtol);
checks(end+1)=check([plan.label '_frozen_paired_values'],pass,err,'atomic required metrics equal frozen paired_data after explicit method/case alignment');
old_rng=rng;cleanup=onCleanup(@()rng(old_rng)); %#ok<NASGU>
rng(plan.seed,'twister');u=rand(plan.N,plan.replicates);
if isfield(saved,'bootstrap_uniform'),frozenU=saved.bootstrap_uniform;else,assert(isfield(saved,'bootU'),'repro:phaseBootstrap','Missing original bootstrap uniforms.');frozenU=saved.bootU;end
[pass,err]=numeric(u,frozenU,0,0);
checks(end+1)=check([plan.label '_frozen_bootstrap_uniforms'],pass,err,'identical frozen shared bootstrap uniforms; deterministic marginal percentile intervals');
checks(end+1)=check([plan.label '_separate_full_denominators'],summary.totalN==plan.N&&all(summary.failure_counts.denominatorN==plan.N),...
    summary.totalN,'separate N40 full failure denominators; no cross-phase pooling');
end
function [out,reference]=project(actual,reference,name)
originalNames=reference.Properties.VariableNames;
if strcmp(name,'paired_comparisons')
    if ismember('dynamicMethod',reference.Properties.VariableNames),reference.methodA=reference.dynamicMethod;reference.methodB=reference.comparatorMethod;end
    if ~ismember('cohort',reference.Properties.VariableNames),reference.cohort=repmat("all_outcomes_finite_pairs",height(reference),1);end
    keys={'comparisonKind','cohort','methodA','methodB','metric'};
else
    keys={'method'};if strcmp(name,'method_summary'),keys={'method','metric'};end
end
% Added identity aliases are removed from final projection to keep exactly
% the frozen column schema. All original numerical/text columns are checked.
if strcmp(name,'paired_comparisons')
    if ~ismember('cohort',actual.Properties.VariableNames),error('repro:phaseCohort','Actual comparisons need declared cohorts.');end
end
index=zeros(height(reference),1);
for j=1:height(reference)
    match=true(height(actual),1);
    for k=1:numel(keys),match=match&string(actual.(keys{k}))==string(reference.(keys{k})(j));end
    hit=find(match);assert(numel(hit)==1,'repro:phaseFrozenComparisonIdentity','Frozen %s row %d has missing/ambiguous scientific identity.',name,j);index(j)=hit;
end
actual=actual(index,:);out=table();
for k=1:numel(originalNames)
    col=originalNames{k};source=col;
    switch col
        case 'dynamicMethod',source='methodA';
        case 'comparatorMethod',source='methodB';
        case 'dynamicWorseCount',source='aWorseCount';
        case 'dynamicBetterCount',source='aBetterCount';
    end
    assert(ismember(source,actual.Properties.VariableNames),'repro:phaseReferenceColumn','Unsupported original reference column %s.',col);
    out.(col)=actual.(source);
end
reference=reference(:,originalNames);
end
function [pass,err]=numeric(a,b,atol,rtol)
pass=isequal(size(a),size(b));err=Inf;if ~pass,return;end
finite=isfinite(a)&isfinite(b);special=isequal(isnan(a),isnan(b))&&isequal(isinf(a),isinf(b))&&all(a(isinf(a))==b(isinf(b)));
d=abs(a(finite)-b(finite));err=0;if ~isempty(d),err=max(d);end
pass=special&&all(d<=atol+rtol*abs(b(finite)));
end
function c=check(name,pass,value,criterion),c=struct('name',name,'pass',logical(pass),'value',value,'criterion',criterion);end
