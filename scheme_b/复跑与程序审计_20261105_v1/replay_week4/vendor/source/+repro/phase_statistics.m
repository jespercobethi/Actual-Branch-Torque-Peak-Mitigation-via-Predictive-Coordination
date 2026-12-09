function summary=phase_statistics(rows,ids,specs,caseIDs,seed,outdir)
%PHASE_STATISTICS Separate paired phase statistics with explicit method IDs.
% Finite failed outcomes remain. Nonfinite values affect only that metric's
% denominator; failures always keep the full N. Case order is frozen by cfg.
if nargin<6,outdir='';end
ids=cellstr(string(ids(:)))';caseIDs=string(caseIDs(:));
rows=repro.phase_order(rows,ids,caseIDs);N=numel(caseIDs);K=numel(ids);B=2000;
metrics={'angle_rmse_deg','capacity_share_rms_Nm'};
flags={'numeric_failure','optimization_failure','current_failure','voltage_failure','speed_failure','tracking_failure','failure'};
assert(all(ismember([metrics flags],rows.Properties.VariableNames)),'repro:phaseFields','Missing metrics or required failure classifications.');
assert(isstruct(specs)&&all(isfield(specs,{'kind','methodA','methodB'}))&&~isempty(specs),...
    'repro:phaseSpecs','Explicit named method comparisons are required.');
values=nan(N,K,numel(metrics));failure_flags=false(N,K,numel(flags));
for p=1:numel(metrics)
    v=rows.(metrics{p});assert(isnumeric(v)&&isreal(v)&&isvector(v),'repro:phaseMetric','Required metrics must be real numeric scalars.');
    values(:,:,p)=reshape(v,K,N)';
end
for f=1:numel(flags)
    v=rows.(flags{f});assert((isnumeric(v)||islogical(v))&&all(isfinite(v))&&all(v==0|v==1),...
        'repro:phaseFlag','Failure flags must be finite binary values.');
    failure_flags(:,:,f)=reshape(logical(v),K,N)';
end
nonfinite_required=any(~isfinite(values),3);reported_numeric=failure_flags(:,:,1);
numeric_failure=reported_numeric|nonfinite_required;all_failure=any(failure_flags,3)|numeric_failure;
physical_failure=any(failure_flags(:,:,3:5),3);
if ismember('physical_failure',rows.Properties.VariableNames)
    v=rows.physical_failure;assert(all(isfinite(v))&&all(v==0|v==1),'repro:phasePhysicalFlag','Physical failure flag must be binary.');
    physical_failure=physical_failure|reshape(logical(v),K,N)';all_failure=all_failure|physical_failure;
end
common_feasible_mask=all(~all_failure,2)&all(all(isfinite(values),3),2);
method_rows=struct('method',{},'metric',{},'totalN',{},'finiteN',{},'numericalFailures',{},...
    'allFailureCount',{},'mean',{},'std',{},'p5',{},'p50',{},'p95',{},'missingN',{});
failure_rows=struct('method',{},'denominatorN',{},'numeric',{},'reportedNumeric',{},...
    'nonfiniteRequiredMetrics',{},'optimization',{},'current',{},'voltage',{},'speed',{},'tracking',{},'any',{},'physical',{});
for k=1:K
    for p=1:numel(metrics)
        v=values(isfinite(values(:,k,p)),k,p);q=quantile7(v,[.05 .5 .95]);
        method_rows(end+1)=struct('method',ids{k},'metric',metrics{p},'totalN',N,'finiteN',numel(v),...
            'numericalFailures',sum(numeric_failure(:,k)),'allFailureCount',sum(all_failure(:,k)),...
            'mean',mean0(v),'std',std0(v),'p5',q(1),'p50',q(2),'p95',q(3),'missingN',N-numel(v)); %#ok<AGROW>
    end
    failure_rows(end+1)=struct('method',ids{k},'denominatorN',N,'numeric',sum(numeric_failure(:,k)),...
        'reportedNumeric',sum(reported_numeric(:,k)),'nonfiniteRequiredMetrics',sum(nonfinite_required(:,k)),...
        'optimization',sum(failure_flags(:,k,2)),'current',sum(failure_flags(:,k,3)),...
        'voltage',sum(failure_flags(:,k,4)),'speed',sum(failure_flags(:,k,5)),...
        'tracking',sum(failure_flags(:,k,6)),'any',sum(all_failure(:,k)),'physical',sum(physical_failure(:,k))); %#ok<AGROW>
end
old_rng=rng;restore=onCleanup(@()rng(old_rng)); %#ok<NASGU>
rng(seed,'twister');bootstrap_uniform=rand(N,B);shared_full_sample_indices=1+floor(N*bootstrap_uniform);
C=numel(specs);differences=nan(N,C,2);paired_masks=false(N,C,2,2);
bootstrap_indices=cell(C,2,2);bootstrap_means=nan(B,C,2,2);
paired_rows=struct('comparisonKind',{},'cohort',{},'methodA',{},'methodB',{},'metric',{},...
    'denominatorN',{},'finitePairs',{},'excludedNonfinitePairs',{},'failureAffectedPairs',{},...
    'meanDifference',{},'stdDifference',{},'p5Difference',{},'p50Difference',{},'p95Difference',{},...
    'ciLower95',{},'ciUpper95',{},'bootstrapFiniteReplicates',{},'bootstrapReplicates',{},'bootstrapSeed',{},...
    'aWorseCount',{},'aBetterCount',{},'tieCount',{},'coverage',{},'baseComparisonKind',{});
for c=1:C
    a=find(strcmp(ids,specs(c).methodA));b=find(strcmp(ids,specs(c).methodB));
    assert(numel(a)==1&&numel(b)==1&&a~=b,'repro:phaseComparisonIdentity','Comparison methods must be two distinct declared IDs.');
    for p=1:2
        differences(:,c,p)=values(:,a,p)-values(:,b,p);
        finite_pair=isfinite(values(:,a,p))&isfinite(values(:,b,p));
        for cohort=1:2
            mask=finite_pair;name='all_outcomes_finite_pairs';denominator=N;kind=specs(c).kind;
            if cohort==2,mask=mask&common_feasible_mask;name='common_feasible_secondary';denominator=sum(common_feasible_mask);kind='secondary_conditional';end
            paired_masks(:,c,p,cohort)=mask;ix=find(mask);n=numel(ix);d=differences(mask,c,p);
            if n>0
                indices=ix(1+floor(n*bootstrap_uniform(1:n,:)));bootstrap_indices{c,p,cohort}=indices;
                all_d=differences(:,c,p);boot=mean(all_d(indices),1)';bootstrap_means(:,c,p,cohort)=boot;
            else,bootstrap_indices{c,p,cohort}=zeros(0,B);boot=nan(B,1);end
            q=quantile7(d,[.05 .5 .95]);ci=quantile7(boot(isfinite(boot)),[.025 .975]);
            paired_rows(end+1)=struct('comparisonKind',char(kind),'cohort',name,'methodA',ids{a},'methodB',ids{b},'metric',metrics{p},...
                'denominatorN',denominator,'finitePairs',n,'excludedNonfinitePairs',denominator-n,...
                'failureAffectedPairs',sum(mask&(all_failure(:,a)|all_failure(:,b))),...
                'meanDifference',mean0(d),'stdDifference',std0(d),'p5Difference',q(1),'p50Difference',q(2),'p95Difference',q(3),...
                'ciLower95',ci(1),'ciUpper95',ci(2),'bootstrapFiniteReplicates',sum(isfinite(boot)),...
                'bootstrapReplicates',B,'bootstrapSeed',seed,'aWorseCount',sum(d>0),'aBetterCount',sum(d<0),...
                'tieCount',sum(d==0),'coverage','marginal_95_percent_unadjusted','baseComparisonKind',char(specs(c).kind)); %#ok<AGROW>
        end
    end
end
method_summary=struct2table(method_rows);failure_counts=struct2table(failure_rows);paired_comparisons=struct2table(paired_rows);
inference_note=['Paired methodA minus methodB comparisons use explicit method IDs and frozen configuration case order. ',...
    'Finite physical/tracking/optimization failures are included; nonfinite metric pairs are excluded only for their metric and remain in full failure denominators. ',...
    'Failure categories overlap. Common feasible is a post-outcome conditional secondary subset, not independent evidence. ',...
    '2000 paired percentile draws share bootstrap uniforms; marginal 95 percent intervals, no multiplicity correction; mixture proportions are not held fixed. ',...
    'Each phase has a separate sample set and is never pooled with other phases. Software 0/N is not hardware safety or failure probability.'];
summary=struct('outdir',outdir,'ids',{ids},'metrics',{metrics},'totalN',N,'commonFeasibleN',sum(common_feasible_mask),...
    'method_summary',method_summary,'failure_counts',failure_counts,'paired_comparisons',paired_comparisons,...
    'bootstrap_seed',seed,'bootstrap_replicates',B,'inference_note',inference_note,'values',values,'caseIDs',caseIDs);
if ~isempty(outdir)
    if ~isfolder(outdir),mkdir(outdir);end
    writetable(method_summary,fullfile(outdir,'method_summary.csv'));writetable(failure_counts,fullfile(outdir,'failure_counts.csv'));
    writetable(paired_comparisons,fullfile(outdir,'paired_comparisons.csv'));
    sample_ids=caseIDs;bootU=bootstrap_uniform;bootstrap_seed=seed;bootstrap_replicates=B; %#ok<NASGU>
    save(fullfile(outdir,'paired_data.mat'),'values','metrics','ids','sample_ids','failure_flags','nonfinite_required',...
        'reported_numeric','numeric_failure','all_failure','physical_failure','common_feasible_mask','specs','differences','paired_masks',...
        'bootstrap_indices','bootstrap_uniform','bootU','shared_full_sample_indices','bootstrap_means','bootstrap_seed','bootstrap_replicates','inference_note','-v7');
    save(fullfile(outdir,'statistics_summary.mat'),'summary','-v7');
    repro.write_text(fullfile(outdir,'statistical_notes.txt'),sprintf('%s\nPaired N=%d; common feasible=%d.\n',inference_note,N,sum(common_feasible_mask)));
end
end
function q=quantile7(v,p)
v=sort(v(:));q=nan(size(p));n=numel(v);if n==0,return;end
for j=1:numel(p),x=1+(n-1)*p(j);lo=floor(x);hi=ceil(x);q(j)=v(lo)+(x-lo)*(v(hi)-v(lo));end
end
function m=mean0(v),if isempty(v),m=NaN;else,m=mean(v);end,end
function s=std0(v),if isempty(v),s=NaN;elseif numel(v)==1,s=0;else,s=std(v,0);end,end
