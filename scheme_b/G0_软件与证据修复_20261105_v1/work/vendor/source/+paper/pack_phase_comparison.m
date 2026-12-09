function result=pack_phase_comparison(runDir,outdir,seed,label,plan)
%PACK_PHASE_COMPARISON Rebuild atomically verified, separate phase evidence.
% Explicit IDs fix Phase94's primary dynamic-PI comparison. Never interpret
% method position or CSV row order as scientific comparison identity.
if nargin<5||isempty(plan),plan=repro.phase_plan(runDir,label);end
assert(strcmp(plan.runDir,char(runDir))&&strcmp(plan.label,char(label))&&seed==plan.seed,...
    'repro:phasePackProtocol','Plan/run/label/bootstrap seed must match the explicit frozen phase protocol.');
if ~isfolder(outdir),mkdir(outdir);end
result=struct('ok',false,'N',plan.N,'outdir',outdir,'checks',[],...
    'sourcePaths',{plan.sourcePaths},'numberTable',table(),'definition',plan.definition);
e=repro.load_phase(plan,1e-9,1e-10);
summary=repro.phase_statistics(e.rows,plan.ids,plan.specs,plan.caseIDs,seed,outdir);
checks=[e.checks repro.compare_phase_statistics(summary,plan,1e-9,1e-10)];
writetable(e.rows,fullfile(outdir,'paired_metrics_copy.csv'));
writetable(struct2table(checks),fullfile(outdir,'checks.csv'));
numbers=number_map(summary,plan,outdir);writetable(numbers,fullfile(outdir,'evidence_numbers.csv'));
P=summary.paired_comparisons;primary=P(strcmp(P.comparisonKind,'primary')&strcmp(P.cohort,'all_outcomes_finite_pairs'),:);
paper.export_table(primary,outdir,'primary_comparison');
sources=struct('phase',label,'source_run',runDir,'atomic_rows',{plan.rowPaths},...
    'configuration_file',fullfile(runDir,'paired_configs.mat'),'submitted_jobs',fullfile(plan.batchDir,'jobs.mat'),...
    'selection_file',fullfile(runDir,'frozen_selection.mat'),'consumed_paths',{plan.sourcePaths},...
    'method_ids',{plan.ids},'case_order',{cellstr(plan.caseIDs)},'comparison_specs',plan.specs,...
    'bootstrap_seed',seed,'bootstrap_replicates',2000,'definition',plan.definition,...
    'not_pooled',true,'generation_function','repro.load_phase / repro.phase_statistics / paper.pack_phase_comparison');
repro.write_text(fullfile(outdir,'evidence_sources.json'),jsonencode(sources));
note=sprintf(['%s rebuilt from frozen atomic rows and exact submitted configurations; original CSV statistics cross-checked by identity.\n'...
    '%s\nN=%d samples stay separate from every other phase and the formal N=200.\n'...
    'Shared paired bootstrap seed %d, B=2000, marginal 95 percent; no multiplicity correction.\n'...
    'Finite failed outcomes retained; missing metrics and full failure denominators reported. Common-feasible rows are conditional secondary results.\n'...
    'No trajectory simulation or new blind test is launched by this pack function.\n'],label,plan.definition,plan.N,seed);
repro.write_text(fullfile(outdir,'notes.txt'),note);
repro.write_text(fullfile(outdir,'result_material.md'),material(primary,summary,plan));
make_figure(summary,outdir,label);
result.checks=checks;result.numberTable=numbers;result.summary=summary;
result.ok=all([checks.pass]);
end
function numbers=number_map(s,plan,outdir)
items=struct('number_id',{},'value',{},'unit',{},'source_run',{},'source_file',{},'selector',{},'formula',{});
M=s.method_summary;P=s.paired_comparisons;F=s.failure_counts;
for j=1:height(M)
    selector=sprintf('method=%s;metric=%s',M.method{j},M.metric{j});
    for name={'mean','std','p5','p50','p95','totalN','finiteN','missingN','numericalFailures','allFailureCount'}
        field=name{1};unit=metric_unit(M.metric{j});if ismember(field,{'totalN','finiteN','missingN','numericalFailures','allFailureCount'}),unit='samples';end
        add(sprintf('%s_%s_%s_%s',plan.label,field,M.method{j},M.metric{j}),M.(field)(j),unit,'method_summary.csv',selector,...
            ['Atomic rows joined to frozen configurations by case_id/method_id; ' field '; all finite failures retained.']);
    end
end
for j=1:height(P)
    selector=sprintf('methodA=%s;methodB=%s;metric=%s;cohort=%s;baseComparisonKind=%s',...
        P.methodA{j},P.methodB{j},P.metric{j},P.cohort{j},P.baseComparisonKind{j});
    for name={'meanDifference','ciLower95','ciUpper95','denominatorN','finitePairs','excludedNonfinitePairs','failureAffectedPairs','aWorseCount','aBetterCount','tieCount'}
        field=name{1};unit=metric_unit(P.metric{j});if ~ismember(field,{'meanDifference','ciLower95','ciUpper95'}),unit='samples';end
        add(sprintf('%s_%s_%s_%s_%s_%s',plan.label,field,P.methodA{j},P.methodB{j},P.metric{j},P.cohort{j}),...
            P.(field)(j),unit,'paired_comparisons.csv',selector,...
            sprintf('methodA - methodB, paired by frozen case_id; %s; marginal paired percentile bootstrap B=2000 seed=%d; no multiplicity correction',field,plan.seed));
    end
end
for j=1:height(F)
    for name=setdiff(F.Properties.VariableNames,{'method'},'stable')
        field=name{1};add(sprintf('%s_failure_%s_%s',plan.label,F.method{j},field),F.(field)(j),'samples',...
            'failure_counts.csv',sprintf('method=%s',F.method{j}),...
            'All attempted samples; overlapping failure classifications; implied numerical failures include missing required metrics.');
    end
end
numbers=struct2table(items);
for k=1:width(numbers),if ~strcmp(numbers.Properties.VariableNames{k},'value'),numbers.(numbers.Properties.VariableNames{k})=string(numbers.(numbers.Properties.VariableNames{k}));end,end
    function add(id,value,unit,file,selector,formula)
        items(end+1)=struct('number_id',id,'value',value,'unit',unit,'source_run',plan.runDir,...
            'source_file',fullfile(outdir,file),'selector',selector,'formula',formula);
    end
end
function unit=metric_unit(metric),unit='Nm';if strcmp(metric,'angle_rmse_deg'),unit='deg';end,end
function note=material(primary,s,plan)
note=sprintf('# Rebuilt %s result material\n\nSource: `%s`.\n\n%s\n\nN=%d; all finite failed outcomes remain; full missing/failure denominators are in tables.\n\n|Primary A minus B metric|Mean|Marginal 95%% interval|Finite/full|A worse|\n|---|---:|---|---|---:|\n',...
    plan.label,plan.runDir,plan.definition,s.totalN);
for j=1:height(primary)
    note=[note sprintf('|%s - %s: %s|%.12g|[%.12g, %.12g]|%d/%d|%d|\n',primary.methodA{j},primary.methodB{j},primary.metric{j},...
        primary.meanDifference(j),primary.ciLower95(j),primary.ciUpper95(j),primary.finitePairs(j),primary.denominatorN(j),primary.aWorseCount(j))]; %#ok<AGROW>
end
note=[note sprintf('\n%s\n\n`checks.csv` compares identity, all frozen statistical columns, paired_data and bootstrap uniforms. `evidence_numbers.csv` records each displayed statistic/denominator. The supplemented failure table is a reconstruction; original files and historical interpretations remain preserved.\n',s.inference_note)];
end
function make_figure(s,outdir,label)
f=figure('Visible','off','Color','w','Position',[100 100 1000 380]);cleanup=onCleanup(@()close(f)); %#ok<NASGU>
labels=cell(size(s.ids));
for k=1:numel(s.ids)
    switch s.ids{k}
        case 'static_capacity_ladrc',labels{k}='Common static';
        case 'dynamic_capacity_ladrc',labels{k}='Dynamic QP';
        case 'observer_torque_pi_v1',labels{k}='Torque PI v1';
        case 'observer_torque_pi_v2_ext',labels{k}='Zero-gain memory';
        case 'capacity_feedforward_v3',labels{k}='Pure FF v3';
        otherwise,labels{k}=s.ids{k};
    end
end
for p=1:2
    subplot(1,2,p);hold on;
    for k=1:numel(s.ids),plot(k+0.12*sin((1:s.totalN)'*2.2),s.values(:,k,p),'.','MarkerSize',10);end
    set(gca,'XTick',1:numel(s.ids),'XTickLabel',labels,'TickLabelInterpreter','none');grid on;box on;
    if p==1,ylabel('Angle RMSE (deg)');else,ylabel('Actual branch share RMS (Nm)');end
    title(sprintf('%s separate N=%d',label,s.totalN));
end
exportgraphics(f,fullfile(outdir,'methods_compare.png'),'Resolution',160);
exportgraphics(f,fullfile(outdir,'methods_compare.pdf'),'ContentType','vector');
end
