function paths=make_figures(summary,e,outdir)
%MAKE_FIGURES Scientific figures computed from rebuilt rows and raw traces.
paths={};standard=study.plot_statistics(summary,e.ids,outdir);
paths=[paths {standard.paired_png,standard.paired_pdf,standard.failures_png,standard.failures_pdf}];
P=summary.paired_comparisons;primary=P(strcmp(P.comparisonKind,'primary')&strcmp(P.cohort,'all_outcomes_finite_pairs'),:);
f=figure('Visible','off','Color','w','Position',[40 40 1050 440]);clean=onCleanup(@()close(f)); %#ok<NASGU>
for j=1:2
    metric='angle_rmse_deg';scale=1e6;unit='Angle RMSE difference (10^{-6} deg)';
    if j==2,metric='capacity_share_rms_Nm';scale=1;unit='Reported-capacity share RMS difference (N m)';end
    row=primary(strcmp(primary.metric,metric),:);assert(height(row)==1,'paper:primary','Exactly one primary row required.');
    ax=subplot(1,2,j);hold(ax,'on');plot(ax,[row.ciLower95 row.ciUpper95]*scale,[1 1],'-','Color',[.15 .35 .65],'LineWidth',2);
    plot(ax,row.meanDifference*scale,1,'o','Color',[.75 .35 .1],'MarkerFaceColor',[.75 .35 .1]);xline(ax,0,'k--');
    ylim(ax,[.5 1.5]);yticks(ax,[]);xlabel(ax,unit);grid(ax,'on');title(ax,'Dynamic minus strong static');
    limits=[min([row.ciLower95 row.meanDifference 0])*scale max([row.ciUpper95 row.meanDifference 0])*scale];
    pad=max((limits(2)-limits(1))*.15,1e-8);xlim(ax,limits+[-pad pad]);
end
sgtitle(sprintf('N=%d; paired marginal 95%% bootstrap intervals, unadjusted',summary.totalN));
paths=[paths export_pair(f,outdir,'primary_zoom')];clear clean
% Preserve individual counterexamples, rather than plotting means alone.
R=e.table;N=height(R)/5;angle=reshape(R.angle_rmse_deg,5,N)';share=reshape(R.capacity_share_rms_Nm,5,N)';
f=figure('Visible','off','Color','w','Position',[40 40 1150 460]);clean=onCleanup(@()close(f)); %#ok<NASGU>
comparisons={angle(:,4),angle(:,5),'Angle RMSE (deg)','strong static';share(:,1),share(:,5),'Share RMS (N m)','capacity master PI'};
for j=1:2
    ax=subplot(1,2,j);a=comparisons{j,1};b=comparisons{j,2};scatter(ax,a,b,22,mod((1:N)'-1,4)+1,'filled');hold(ax,'on');
    top=max([a;b])*1.04;plot(ax,[0 top],[0 top],'k--');xlim(ax,[0 top]);ylim(ax,[0 top]);axis(ax,'square');grid(ax,'on');
    xlabel(ax,[comparisons{j,4} ': ' comparisons{j,3}]);ylabel(ax,['dynamic: ' comparisons{j,3}]);
    title(ax,sprintf('Dynamic higher: %d/%d; equal: %d/%d',sum(b>a),N,sum(b==a),N));
end
colormap(f,[.16 .38 .64;.80 .40 .15;.30 .60 .35;.55 .35 .65]);
sgtitle('Individual paired outcomes; diagonal marks equality (colors: four predefined classes)');
paths=[paths export_pair(f,outdir,'paired_counterexamples')];clear clean
% Fixed first sample in each class, with both methods on the same axes.
f=figure('Visible','off','Color','w','Position',[40 40 1250 1100]);clean=onCleanup(@()close(f)); %#ok<NASGU>
classes={'normal','third-branch derating','high load / static capacity shortage','delayed report / noise'};
for k=1:4
    s=e.trajectories{(k-1)*2+1};d=e.trajectories{(k-1)*2+2};
    ax=subplot(4,2,(k-1)*2+1);hold(ax,'on');
    plot(ax,d.t,d.beta_ref*180/pi,'k:','LineWidth',1.2);plot(ax,s.t,s.beta*180/pi,'Color',[.2 .4 .7]);plot(ax,d.t,d.beta*180/pi,'Color',[.8 .35 .1]);
    ylabel(ax,'Blade angle (deg)');title(ax,sprintf('Class %d: %s; test_%03d',k,classes{k},k),'Interpreter','none');grid(ax,'on');
    if k==1,legend(ax,{'original reference','strong static','dynamic'},'Location','northwest');end
    ax=subplot(4,2,(k-1)*2+2);hold(ax,'on');
    rs=s.capacity_reported./sum(s.capacity_reported,2);rd=d.capacity_reported./sum(d.capacity_reported,2);
    es=s.tau-rs.*sum(s.tau,2);ed=d.tau-rd.*sum(d.tau,2);
    plot(ax,s.t,sqrt(mean(es.^2,2)),'Color',[.2 .4 .7]);plot(ax,d.t,sqrt(mean(ed.^2,2)),'Color',[.8 .35 .1]);
    ylabel(ax,'Share RMS (Nm)');title(ax,'Instantaneous deviation from reported share');grid(ax,'on');
    if k==4,xlabel(ax,'Time (s)');xlabel(subplot(4,2,7),'Time (s)');end
end
sgtitle('Fixed representative traces: first sample of each predefined class; no outcome-based selection');
paths=[paths export_pair(f,outdir,'representative_trajectories')];clear clean
end
function paths=export_pair(f,outdir,stem)
paths={fullfile(outdir,[stem '.png']),fullfile(outdir,[stem '.pdf'])};
exportgraphics(f,paths{1},'Resolution',220);exportgraphics(f,paths{2},'ContentType','vector');
end
