function summarize_ablation(rows,outdir)
N=numel(rows)/6;assert(mod(N,1)==0);ids={rows(1:6).method_id};metrics={'angle_rmse_deg','capacity_share_rms_Nm'};
stream=RandStream('mt19937ar','Seed',930998);indices=1+floor(N*rand(stream,N,2000));summ=struct([]);paired=struct([]);values=zeros(N,6,2);
for p=1:2
    values(:,:,p)=reshape([rows.(metrics{p})],6,N)';
    for a=1:6
        v=values(:,a,p);finite=isfinite(v);q=pct(v(finite),[.05 .5 .95]);
        summ=[summ;struct('variant',ids{a},'metric',metrics{p},'N',N,'finiteN',sum(finite),'failures',sum([rows(a:6:end).failure]),...
            'mean',mean(v(finite)),'std',std(v(finite)),'p5',q(1),'p50',q(2),'p95',q(3))]; %#ok<AGROW>
        if a==4,continue;end
        delta=values(:,4,p)-v;finite=isfinite(delta);d=delta(finite);n=numel(d);
        if n==N,ix=indices;else,ix=1+floor(n*rand(stream,n,2000));end
        boots=mean(d(ix),1);ci=pct(boots,[.025 .975]);
        paired=[paired;struct('comparator',ids{a},'metric',metrics{p},'N',N,'finitePairs',n,...
            'mean_full_minus_variant',mean(d),'lower95',ci(1),'upper95',ci(2),'exploratory',true,'seed',930998)]; %#ok<AGROW>
    end
end
writetable(struct2table(summ),fullfile(outdir,'ablation_summary.csv'));writetable(struct2table(paired),fullfile(outdir,'ablation_paired.csv'));
save(fullfile(outdir,'ablation_paired_data.mat'),'values','ids','metrics','indices','-v7');
f=figure('Visible','off','Color','w','Position',[40 40 1100 500]);
subplot(1,2,1);bar(mean(values(:,:,1),1));xticks(1:6);xticklabels(strrep(ids,'_',' '));xtickangle(30);ylabel('Angle RMSE (deg)');grid on;
subplot(1,2,2);bar(mean(values(:,:,2),1)/1000);xticks(1:6);xticklabels(strrep(ids,'_',' '));xtickangle(30);ylabel('Capacity-share RMS (kNm)');grid on;
sgtitle('20 paired pilot samples: exploratory ablation, fixed dynamic gains');
exportgraphics(f,fullfile(outdir,'ablation20.png'),'Resolution',160);exportgraphics(f,fullfile(outdir,'ablation20.pdf'),'ContentType','vector');close(f);
end
function q=pct(v,p)
v=sort(v(:));q=nan(size(p));n=numel(v);if n==0,return;end
for i=1:numel(p),x=1+(n-1)*p(i);lo=floor(x);hi=ceil(x);q(i)=v(lo)+(x-lo)*(v(hi)-v(lo));end
end
