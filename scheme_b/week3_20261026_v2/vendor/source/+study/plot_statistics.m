function paths=plot_statistics(summary,ids,outdir)
%PLOT_STATISTICS Export static scientific figures from study.statistics.
if nargin<2||isempty(ids),ids=summary.ids;
elseif nargin==2&&(ischar(ids)||isstring(ids)&&isscalar(ids)),outdir=char(ids);ids=summary.ids;end
if nargin<3&&~exist('outdir','var')||isempty(outdir),outdir=summary.outdir;end
ids=cellstr(string(ids(:)))';
if ~isfolder(outdir),mkdir(outdir);end
T=summary.paired_comparisons;F=summary.failure_counts;
comparators=[4 1 2 3];labels=strrep(ids(comparators),'_',' ');
units={'Angle RMSE difference (deg)','Capacity share RMS difference (N m)'};
fig=figure('Visible','off','Color','w','Position',[50 50 1400 760]);
cleanup=onCleanup(@()close(fig)); %#ok<NASGU>
layout=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');
for cohort=1:2
    for p=1:2
        ax=nexttile(layout,(cohort-1)*2+p);hold(ax,'on');means=nan(4,1);low=means;high=means;counts=zeros(4,1);
        cohort_name='all_outcomes_finite_pairs';if cohort==2,cohort_name='common_feasible_secondary';end
        for c=1:4
            pick=strcmp(T.metric,summary.metrics{p})&strcmp(T.cohort,cohort_name)&strcmp(T.comparatorMethod,ids{comparators(c)});
            one=T(pick,:);assert(height(one)==1,'study:plot:row','Expected one paired result per comparison.');
            means(c)=one.meanDifference;low(c)=one.ciLower95;high(c)=one.ciUpper95;counts(c)=one.finitePairs;
            if isfinite(means(c))
                color=[.16 .38 .64];if c==1,color=[.75 .35 .13];end
                plot(ax,[low(c) high(c)],[c c],'-','Color',color,'LineWidth',2);
                plot(ax,means(c),c,'o','Color',color,'MarkerFaceColor',color,'MarkerSize',6);
            end
        end
        xline(ax,0,'--','Color',[.4 .4 .4]);ylim(ax,[.5 4.5]);
        ticklabels=cell(4,1);for c=1:4,ticklabels{c}=sprintf('%s  (n = %d)',labels{c},counts(c));end
        set(ax,'YTick',1:4,'YTickLabel',ticklabels,'YDir','reverse','FontSize',10,'TickLabelInterpreter','none');
        xlabel(ax,units{p});grid(ax,'on');box(ax,'on');
        if cohort==1,title(ax,'All finite paired outcomes (failures included)');
        else,title(ax,sprintf('Conditional common feasible subset (N = %d)',summary.commonFeasibleN));end
        if all(~isfinite(means)),text(ax,.5,.5,'No finite pairs','Units','normalized','HorizontalAlignment','center');end
    end
end
title(layout,'Dynamic minus comparator: mean and marginal 95% paired bootstrap interval');
subtitle(layout,sprintf('N = %d; %d resamples; seed %d; intervals unadjusted for multiplicity',...
    summary.totalN,summary.bootstrap_replicates,summary.bootstrap_seed));
paths.paired_png=fullfile(outdir,'paired_comparisons.png');paths.paired_pdf=fullfile(outdir,'paired_comparisons.pdf');
exportgraphics(fig,paths.paired_png,'Resolution',220);exportgraphics(fig,paths.paired_pdf,'ContentType','vector');
clear cleanup
fig=figure('Visible','off','Color','w','Position',[50 50 1450 660]);cleanup=onCleanup(@()close(fig)); %#ok<NASGU>
ax=axes(fig);categories={'numeric','optimization','current','voltage','speed','tracking','any'};
counts=zeros(5,7);for j=1:7,counts(:,j)=F.(categories{j});end
bar(ax,counts,'grouped');set(ax,'XTick',1:5,'XTickLabel',strrep(ids,'_',' '),...
    'FontSize',11,'TickLabelInterpreter','none');xtickangle(ax,15);
ylabel(ax,'Failed sample count');ylim(ax,[0 max(1,summary.totalN)*1.06]);grid(ax,'on');box(ax,'on');
legend(ax,categories,'Location','northoutside','Orientation','horizontal','Interpreter','none');
title(ax,sprintf('Observed failure flags in hypothetical paired samples (denominator N = %d per method)',summary.totalN));
subtitle(ax,'Categories overlap; any counts their union; zero counts are retained');
paths.failures_png=fullfile(outdir,'failure_counts.png');paths.failures_pdf=fullfile(outdir,'failure_counts.pdf');
exportgraphics(fig,paths.failures_png,'Resolution',220);exportgraphics(fig,paths.failures_pdf,'ContentType','vector');
end
