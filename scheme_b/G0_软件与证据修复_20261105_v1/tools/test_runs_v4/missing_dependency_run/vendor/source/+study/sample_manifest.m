function sample_manifest(jobs,outdir)
records=struct([]);
for k=1:numel(jobs)
    c=jobs{k};p=c.plant;
    row=struct('case_id',c.scenario.name,'method_id',c.method_id,'sample_seed',c.sample.seed,...
        'sensor_seed',c.measurement.seed,'class',c.sample.class,'true_Udc_V',p.Udc,...
        'true_Jbeta',p.Jbeta,'true_bbeta',p.bbeta,'report_delay_s',c.scenario.report_delay);
    for key={'J','k','c','b','Rs','Ld','Lq','psi'}
        for i=1:3,row.(sprintf('true_%s%d',key{1},i))=p.(key{1})(i);end
    end
    records=[records;row]; %#ok<AGROW>
end
writetable(struct2table(records),fullfile(outdir,'sample_manifest.csv'));
end
