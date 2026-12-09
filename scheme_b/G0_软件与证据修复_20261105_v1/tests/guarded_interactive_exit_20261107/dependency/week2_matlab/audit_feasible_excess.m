function audit_feasible_excess()
root=fileparts(fileparts(mfilename('fullpath')));
p=fullfile(root,'results','postprocess_v1');
tbl=readtable(fullfile(p,'control_feasibility_diagnostics.csv'),'TextType','string');rows={};
for i=1:height(tbl)
 if tbl.next_actual_violation_when_nominal_feasible_steps(i)==0,continue;end
 data=load(fullfile(root,'results','closed_loop_v1',[char(tbl.case_id(i)) '__' char(tbl.variant(i)) '.mat']),'r');r=data.r;
 every=round(r.cfg.numerics.motion_period/r.cfg.numerics.Ts);ix=(1:every:numel(r.t)-1)+every;
 good=~[r.motion.b_output_infeasible]';ex=max(max(abs(r.tau(ix,:)),[],2)-tbl.limit_Nm(i),0);
 rows{end+1}=struct('case_id',char(tbl.case_id(i)),'variant',char(tbl.variant(i)),...
  'max_next_actual_excess_while_nominal_feasible_Nm',max(ex(good)),...
  'count_above_1Nm_while_nominal_feasible',sum(good&ex>1),...
  'original_count_above_1e_6Nm',sum(good&ex>1e-6));
end
writetable(struct2table([rows{:}]),fullfile(p,'feasible_excess_magnitudes.csv'));
disp(struct2table([rows{:}]));
end

