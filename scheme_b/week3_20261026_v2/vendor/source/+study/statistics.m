function summary=statistics(rows,ids,outdir,seed)
%STATISTICS Paired descriptive statistics with failed finite outcomes retained.
% Input has five rows per sample, in ids order. CI coverage is marginal 95%,
% with no multiplicity correction and no interpretation as safety evidence.
if nargin<4||isempty(seed),seed=930999;end
if nargin<3||isempty(outdir),error('study:statistics:outdir','An output directory is required.');end
ids=cellstr(string(ids(:)))';
assert(numel(ids)==5&&numel(unique(ids))==5,'study:statistics:methods','Five unique method IDs are required.');
if isstruct(rows),rows=struct2table(rows);end
assert(istable(rows)&&height(rows)>0&&mod(height(rows),5)==0,...
    'study:statistics:rows','Rows must contain N complete five-method samples.');
metrics={'angle_rmse_deg','capacity_share_rms_Nm'};
flags={'numeric_failure','optimization_failure','current_failure','voltage_failure','speed_failure','tracking_failure','failure'};
required=[{'case_id','method_id'} metrics flags];
assert(all(ismember(required,rows.Properties.VariableNames)),...
    'study:statistics:fields','Required metrics, case/method IDs, or failure flags are missing.');
N=height(rows)/5;K=5;P=numel(metrics);B=2000;
method_order=reshape(string(rows.method_id),K,N)';
assert(all(all(method_order==repmat(string(ids),N,1))),...
    'study:statistics:order','Expected sample-major rows in the supplied method order.');
case_order=reshape(string(rows.case_id),K,N)';
assert(all(all(case_order==case_order(:,1))),...
    'study:statistics:pairing','All five methods must have the same case ID for each sample.');
assert(numel(unique(case_order(:,1)))==N,'study:statistics:duplicate','Case IDs must identify unique paired samples.');
values=nan(N,K,P);failure_flags=false(N,K,numel(flags));
for p=1:P
    v=rows.(metrics{p});assert(isnumeric(v)&&isreal(v)&&numel(v)==N*K,...
        'study:statistics:metric','Metrics must be real scalar numeric values.');
    values(:,:,p)=reshape(v,K,N)';
end
for f=1:numel(flags)
    v=rows.(flags{f});assert((isnumeric(v)||islogical(v))&&all(isfinite(v(:)))&&all(v(:)==0|v(:)==1),...
        'study:statistics:flag','Failure flags must be finite zero/one scalar values.');
    failure_flags(:,:,f)=reshape(logical(v),K,N)';
end
% Any nonfinite required metric is explicitly counted as a numerical failure,
% even if an upstream failure flag was incorrectly absent.
nonfinite_required=any(~isfinite(values),3);
reported_numeric=failure_flags(:,:,1);
numeric_failure=reported_numeric|nonfinite_required;
all_failure=any(failure_flags,3)|numeric_failure;
common_feasible_mask=all(~all_failure,2)&all(all(isfinite(values),3),2);
if ~isfolder(outdir),mkdir(outdir);end
method_rows=struct('method',{},'metric',{},'totalN',{},'finiteN',{},'numericalFailures',{},...
    'allFailureCount',{},'mean',{},'std',{},'p5',{},'p50',{},'p95',{});
for k=1:K
    for p=1:P
        finite=values(isfinite(values(:,k,p)),k,p);qs=local_quantile(finite,[.05 .5 .95]);
        method_rows(end+1)=struct('method',ids{k},'metric',metrics{p},'totalN',N,...
            'finiteN',numel(finite),'numericalFailures',sum(numeric_failure(:,k)),...
            'allFailureCount',sum(all_failure(:,k)),'mean',local_mean(finite),'std',local_std(finite),...
            'p5',qs(1),'p50',qs(2),'p95',qs(3)); %#ok<AGROW>
    end
end
failure_rows=struct('method',{},'denominatorN',{},'numeric',{},'reportedNumeric',{},...
    'nonfiniteRequiredMetrics',{},'optimization',{},'current',{},'voltage',{},'speed',{},'tracking',{},'any',{});
for k=1:K
    failure_rows(end+1)=struct('method',ids{k},'denominatorN',N,'numeric',sum(numeric_failure(:,k)),...
        'reportedNumeric',sum(reported_numeric(:,k)),'nonfiniteRequiredMetrics',sum(nonfinite_required(:,k)),...
        'optimization',sum(failure_flags(:,k,2)),'current',sum(failure_flags(:,k,3)),...
        'voltage',sum(failure_flags(:,k,4)),'speed',sum(failure_flags(:,k,5)),...
        'tracking',sum(failure_flags(:,k,6)),'any',sum(all_failure(:,k))); %#ok<AGROW>
end
% A single draw matrix is reused across methods and metrics. For a cohort
% containing every sample, bootstrap_indices is exactly the same N-by-B
% matrix in every comparison. Missing pairs use the shared uniforms mapped
% into their declared finite-pair cohort, without unpaired imputation.
old_rng=rng;restore_rng=onCleanup(@()rng(old_rng)); %#ok<NASGU>
rng(seed,'twister');bootstrap_uniform=rand(N,B);
shared_full_sample_indices=1+floor(N*bootstrap_uniform);
comparators=[4 1 2 3];C=numel(comparators);
differences=nan(N,C,P);paired_masks=false(N,C,P,2);
bootstrap_indices=cell(C,P,2);bootstrap_means=nan(B,C,P,2);
paired_rows=struct('comparisonKind',{},'cohort',{},'dynamicMethod',{},'comparatorMethod',{},...
    'metric',{},'denominatorN',{},'finitePairs',{},'excludedNonfinitePairs',{},'failureAffectedPairs',{},...
    'meanDifference',{},'stdDifference',{},'p5Difference',{},'p50Difference',{},'p95Difference',{},...
    'ciLower95',{},'ciUpper95',{},'bootstrapFiniteReplicates',{},'bootstrapReplicates',{},'bootstrapSeed',{},'coverage',{});
for c=1:C
    k=comparators(c);kind='secondary';if k==4,kind='primary';end
    for p=1:P
        differences(:,c,p)=values(:,5,p)-values(:,k,p);
        finite_pair=isfinite(values(:,5,p))&isfinite(values(:,k,p));
        for cohort=1:2
            mask=finite_pair;name='all_outcomes_finite_pairs';denominator=N;
            if cohort==2,mask=mask&common_feasible_mask;name='common_feasible_secondary';denominator=sum(common_feasible_mask);end
            paired_masks(:,c,p,cohort)=mask;sample_index=find(mask);n=numel(sample_index);d=differences(mask,c,p);
            if n>0
                indices=sample_index(1+floor(n*bootstrap_uniform(1:n,:)));
                bootstrap_indices{c,p,cohort}=indices;
                full_d=differences(:,c,p);boot=mean(full_d(indices),1)';
                bootstrap_means(:,c,p,cohort)=boot;
            else
                bootstrap_indices{c,p,cohort}=zeros(0,B);boot=nan(B,1);
            end
            ci=local_quantile(boot(isfinite(boot)),[.025 .975]);qs=local_quantile(d,[.05 .5 .95]);
            pair_kind=kind;if cohort==2,pair_kind='secondary_conditional';end
            paired_rows(end+1)=struct('comparisonKind',pair_kind,'cohort',name,'dynamicMethod',ids{5},...
                'comparatorMethod',ids{k},'metric',metrics{p},'denominatorN',denominator,...
                'finitePairs',n,'excludedNonfinitePairs',denominator-n,...
                'failureAffectedPairs',sum(mask&(all_failure(:,5)|all_failure(:,k))),...
                'meanDifference',local_mean(d),'stdDifference',local_std(d),...
                'p5Difference',qs(1),'p50Difference',qs(2),'p95Difference',qs(3),...
                'ciLower95',ci(1),'ciUpper95',ci(2),'bootstrapFiniteReplicates',sum(isfinite(boot)),...
                'bootstrapReplicates',B,'bootstrapSeed',seed,'coverage','marginal_95_percent_unadjusted'); %#ok<AGROW>
        end
    end
end
method_summary=struct2table(method_rows);failure_counts=struct2table(failure_rows);paired_comparisons=struct2table(paired_rows);
writetable(method_summary,fullfile(outdir,'method_summary.csv'));
writetable(failure_counts,fullfile(outdir,'failure_counts.csv'));
writetable(paired_comparisons,fullfile(outdir,'paired_comparisons.csv'));
bootstrap_seed=seed;bootstrap_replicates=B;sample_ids=case_order(:,1);
inference_note=['Paired differences are dynamic minus comparator. Finite physical, tracking and optimization failures are included. ',...
    'Nonfinite metric pairs are excluded only from that metric and remain in the full failure denominator. ',...
    'Intervals are marginal 95% percentile bootstrap intervals with 2000 replicates; no multiplicity adjustment. ',...
    'Common feasible is the post-outcome subset with finite required metrics and no recorded failures for any of five methods; ',...
    'its results are conditional secondary analyses, not failure-rate or engineering-safety evidence. ',...
    'Failure categories overlap. Hypothetical study populations do not identify actual hardware failure probabilities.'];
save(fullfile(outdir,'paired_data.mat'),'values','metrics','ids','sample_ids','failure_flags',...
    'nonfinite_required','reported_numeric','numeric_failure','all_failure','common_feasible_mask',...
    'comparators','differences','paired_masks','bootstrap_indices','bootstrap_uniform',...
    'shared_full_sample_indices','bootstrap_means','bootstrap_seed','bootstrap_replicates','inference_note','-v7');
fid=fopen(fullfile(outdir,'statistical_notes.txt'),'w');assert(fid>=0,'study:statistics:write','Cannot write notes.');
close_file=onCleanup(@()fclose(fid)); %#ok<NASGU>
fprintf(fid,'%s\nTotal paired samples: %d. Common feasible subset: %d.\n',inference_note,N,sum(common_feasible_mask));
summary=struct('outdir',outdir,'ids',{ids},'metrics',{metrics},'totalN',N,'commonFeasibleN',sum(common_feasible_mask),...
    'method_summary',method_summary,'failure_counts',failure_counts,'paired_comparisons',paired_comparisons,...
    'bootstrap_seed',seed,'bootstrap_replicates',B,'inference_note',inference_note);
save(fullfile(outdir,'statistics_summary.mat'),'summary','-v7');
end

function m=local_mean(v)
if isempty(v),m=NaN;else,m=mean(v);end
end

function s=local_std(v)
if isempty(v),s=NaN;elseif numel(v)==1,s=0;else,s=std(v,0);end
end

function q=local_quantile(v,prob)
% Linear interpolation between ordered observations (Hyndman-Fan type 7).
v=sort(v(:));q=nan(size(prob));n=numel(v);if n==0,return;end
for j=1:numel(prob)
    position=1+(n-1)*prob(j);lo=floor(position);hi=ceil(position);
    q(j)=v(lo)+(position-lo)*(v(hi)-v(lo));
end
end
