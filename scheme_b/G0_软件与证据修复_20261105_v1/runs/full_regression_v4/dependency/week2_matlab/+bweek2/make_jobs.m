function [jobs,protocol]=make_jobs(root)
protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));
data=load(protocol.source_jobs);all=data.jobs;
jobs=cell(1,numel(protocol.case_ids));
for k=1:numel(jobs)
 sourceIndex=protocol.source_indices(k);
 ix=find(cellfun(@(c)c.sample.index==sourceIndex&&strcmp(c.method_id,'dynamic_capacity_ladrc'),all),1);
 assert(~isempty(ix));cfg=all{ix};label=protocol.case_ids{k};
 if startsWith(label,'S')
  shift=protocol.shifted_cases.(label);
  cfg.scenario.reference_start=cfg.scenario.reference_start+shift.reference_shift_s;
  cfg.scenario.load_schedule(2:end,1)=cfg.scenario.load_schedule(2:end,1)+shift.load_shift_s;
  cfg.scenario.capacity_schedule(2:end,1)=cfg.scenario.capacity_schedule(2:end,1)+shift.capacity_shift_s;
  cfg.scenario.events=unique([cfg.scenario.reference_start;cfg.scenario.load_schedule(:,1);...
   cfg.scenario.capacity_schedule(:,1);cfg.scenario.capacity_schedule(:,1)+cfg.scenario.report_delay])';
  cfg.sample.split='week2_shifted_development';
 end
 cfg.scenario.name=label;cfg.b_source_index=sourceIndex;cfg.b_case_id=label;
 jobs{k}=cfg;
end
end

