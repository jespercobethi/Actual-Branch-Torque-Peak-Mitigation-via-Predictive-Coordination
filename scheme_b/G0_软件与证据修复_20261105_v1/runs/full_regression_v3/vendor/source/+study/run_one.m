function row=run_one(cfg,outdir,label)
% Preserve every successful or failed attempt, including exact config.
timer=tic;
try
    r=pitch.simulate(cfg);row=study.evaluate(r);row.wall_seconds=toc(timer);
    save(fullfile(outdir,[label '.mat']),'r','row','-v7');
catch ME
    dummy=study.empty_row(cfg);row=dummy;row.wall_seconds=toc(timer);
    failure=getReport(ME,'extended','hyperlinks','off');
    save(fullfile(outdir,[label '_failed.mat']),'cfg','failure','row','-v7');
    fid=fopen(fullfile(outdir,[label '_FAILURE.txt']),'w');fprintf(fid,'%s',failure);fclose(fid);
end
fprintf('%s %s angle=%.5g share=%.5g speed=%.5g\n',label,row.status,row.angle_rmse_deg,row.capacity_share_rms_Nm,row.motor_speed_peak_rpm);
end
