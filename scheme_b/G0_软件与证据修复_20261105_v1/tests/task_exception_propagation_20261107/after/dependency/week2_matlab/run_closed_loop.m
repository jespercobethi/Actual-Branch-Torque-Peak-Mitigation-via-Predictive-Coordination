function run_closed_loop(stage,last_task)
if nargin<1,stage='closed_loop_v1';end
if nargin<2,last_task=40;end
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'matlab'));
[jobs,protocol]=bweek2.make_jobs(root);variants=protocol.variants;h=protocol.nodes_s(:)';
out=fullfile(root,'results',stage);if ~isfolder(out),mkdir(out);end
save(fullfile(out,'jobs.mat'),'jobs','protocol','-v7');
clock=tic;taskcount=numel(jobs)*numel(variants);
for task=1:min(taskcount,last_task)
 ci=ceil(task/numel(variants));vi=mod(task-1,numel(variants))+1;cfg=jobs{ci};variant=variants{vi};
 label=[cfg.b_case_id '__' variant];donefile=fullfile(out,[label '_DONE.json']);
 failfile=fullfile(out,[label '_FAILED.json']);
 if isfile(donefile)||isfile(failfile),fprintf('SKIP_EXISTING %d %s\n',task,label);continue;end
 fprintf('START %d/%d %s\n',task,taskcount,label);
 started=tic;
 try
  r=bweek2.simulate(cfg,variant,h);wall=toc(started);
  row=bweek2.evaluate(r,variant);row.wall_seconds=wall;
  regression=struct('applicable',false);
  if strcmp(variant,'terminal_frozen')&&~startsWith(cfg.b_case_id,'S')
   old=bweek2.load_trace(fullfile(protocol.source_traces,sprintf('test_s%03d_m5.mat',cfg.b_source_index)));
   regression=struct('applicable',true,'max_state_difference',max(abs(r.x(:)-old.x(:))),...
    'max_tau_difference_Nm',max(abs(r.tau(:)-old.tau(:))),...
    'max_input_voltage_difference_V',max(abs([r.Ud(:)-old.Ud(:);r.Uq(:)-old.Uq(:)])));
   regression.passed=regression.max_state_difference<1e-7&&regression.max_tau_difference_Nm<1e-5&&regression.max_input_voltage_difference_V<1e-7;
   assert(regression.passed,'bweek2:regression','Frozen terminal regression failed.');
  end
  tmp=fullfile(out,[label '.partial.mat']);save(tmp,'r','row','regression','-v7');movefile(tmp,fullfile(out,[label '.mat']));
  writetable(struct2table(row),fullfile(out,[label '_metrics.csv']));
  receipt=struct('status','DONE','task',task,'case_id',cfg.b_case_id,'variant',variant,...
   'wall_seconds',wall,'regression',regression,'legacy_software_failure',row.legacy_software_failure,...
   'output_infeasible_steps',row.output_infeasible_steps,'actual_output_excess_peak_Nm',row.actual_output_excess_peak_Nm,...
   'scope','Development prototype. Output-infeasible fallback does not guarantee output constraints.');
  bweek2.write_json(donefile,receipt);
  fprintf('DONE %d/%d %s %.1fs tau_peak=%.1f infeasible=%d actual_excess=%.1f\n',...
   task,taskcount,label,wall,row.tau_peak_Nm,row.output_infeasible_steps,row.actual_output_excess_peak_Nm);
 catch ME
  failure=struct('status','FAILED','task',task,'case_id',cfg.b_case_id,'variant',variant,...
   'identifier',ME.identifier,'message',ME.message,'report',getReport(ME,'extended','hyperlinks','off'));
  bweek2.write_json(failfile,failure);
  fprintf('FAILED %d/%d %s %s\n',task,taskcount,label,ME.message);
 end
 fid=fopen(fullfile(out,'progress.txt'),'w');fprintf(fid,'%d/%d elapsed %.1f s\n',task,taskcount,toc(clock));fclose(fid);
end
% Only per-task files; never ingest the prior aggregate all_metrics.csv.
metrics=dir(fullfile(out,'*__*_metrics.csv'));all={};
for k=1:numel(metrics),a=readtable(fullfile(metrics(k).folder,metrics(k).name),'TextType','string');all{end+1}=a;end
if ~isempty(all),writetable(vertcat(all{:}),fullfile(out,'all_metrics.csv'));end
reports=dir(fullfile(out,'*_DONE.json'));fails=dir(fullfile(out,'*_FAILED.json'));
summary=struct('planned_tasks',taskcount,'done_tasks',numel(reports),'failed_tasks',numel(fails),...
 'all_tasks_accounted_for',numel(reports)+numel(fails)==taskcount,'elapsed_this_call_seconds',toc(clock),...
 'scope','Eight development cases x five variants. No tuning, no confirmation or robust-output guarantee.');
bweek2.write_json(fullfile(out,'batch_summary.json'),summary);disp(summary);
end

