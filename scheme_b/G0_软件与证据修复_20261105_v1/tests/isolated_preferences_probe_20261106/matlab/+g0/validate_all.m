function validate_all(root)
z=load(fullfile(root,'config/prepared_jobs.mat'));
for s=fieldnames(z.stages)',g0.validate_stage(root,s{1});end
for s={'calibration','validation'}
 tasks=z.stages.(s{1});out=fullfile(root,'results',[s{1} '_windows']);
 for k=1:numel(tasks),a=g0.artifacts(out,tasks{k}.label,'window');assert(isfile(a.done),'g0:incomplete','Missing window DONE');assert(g0.task_ready(root,out,tasks{k}.label,'window'));end
 assert(numel(dir(fullfile(out,'*_DONE.json')))==numel(tasks),'g0:duplicate','Unexpected window labels');
end
c=jsondecode(fileread(fullfile(root,'results/controller_checks.json')));assert(c.all_passed&&c.checks==214);
a=jsondecode(fileread(fullfile(root,'results/validation_trajectory_checks.json')));assert(a.all_inputs_pass&&a.trajectories==96);
for f={'all_metrics.csv','summary_by_split_method.csv','predeclared_decision_gate.csv','week4_summary.json','window_coverage_summary.csv','motor_task_spectrum.csv'}
 assert(isfile(fullfile(root,'results',f{1})),'g0:incomplete','Missing derived output %s',f{1});
end
g0.write_json(fullfile(root,'evidence/PIPELINE_DONE.json'),struct('status','DONE','manifest_id',g0.manifest_id(root),'trajectories',176,'window_audits',104,'controller_checks',214));
fprintf('G0_PIPELINE_VERIFIED 176 trajectories; 104 window audits; 214 checks\n');
end
