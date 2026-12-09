function row=evaluate(r,variant,options)
row=bweek2.evaluate(r,variant);d=r.motion;dt=r.cfg.numerics.Ts;n=size(r.Ud,1);
row.split=r.cfg.w3_split;row.evaluation_limit_Nm=r.cfg.w3_eval_limit_Nm;
row.recovery_enabled=startsWith(variant,'recover')||startsWith(variant,'govern');
row.recovery_steps=sum([d.w3_recovery_used]);row.total_governance_steps=sum(abs([d.w3_governance_delta_Nm])>.02);
row.total_governance_absolute_impulse_Nms=sum(abs([d.w3_governance_delta_Nm]))*r.cfg.numerics.motion_period;
row.max_total_governance_change_Nm=max(abs([d.w3_governance_delta_Nm]));
row.max_uniform_slack_Nm=max([d.w3_minimum_uniform_slack_Nm]);
row.slack_integral_Nms=sum([d.w3_minimum_uniform_slack_Nm])*r.cfg.numerics.motion_period;
row.final_tight_hard_infeasible_steps=sum(~[d.w3_final_tight_hard_feasible]);
row.numeric_failure_steps=sum([d.w3_numeric_failure]);
row.max_relaxed_constraint_residual_Nm=max([d.w3_relaxed_residual_Nm]);
L=row.evaluation_limit_Nm;ex=max(abs(r.tau)-L,0);v=ex(1:n,:);
row.common_excess_peak_Nm=max(ex(:));row.common_excess_integral_Nms=sum(v(:))*dt;
row.common_excess_any_branch_s=sum(any(v>1e-6,2))*dt;
row.common_excess_branch_s=sum(v(:)>1e-6)*dt;
row.load_work_J=sum(r.load(1:n).*r.beta_dot(1:n))*dt;
every=round(r.cfg.numerics.motion_period/dt);ix=1:every:n;
row.max_raw_governed_deflection_deg=max(abs([d.beta_governed]'-r.beta_ref(ix)))*180/pi;
pred=cat(3,d.b_node_predictions);first=squeeze(pred(:,1,:))';
actual=r.tau(ix+every,:);error=abs(actual-first);
row.actual_1ms_error_max_Nm=max(error(:));
row.empirical_audit_available=isfield(options,'audit_margin_Nm');
if row.empirical_audit_available
 margin=options.audit_margin_Nm(:,1)';
 mask=error>margin+.02;
 row.executed_1ms_uncovered_updates=sum(any(mask,2));
 row.executed_1ms_uncovered_branch_points=sum(mask(:));
 row.executed_trajectory_covered=~any(mask(:));
else
 row.executed_1ms_uncovered_updates=NaN;row.executed_1ms_uncovered_branch_points=NaN;row.executed_trajectory_covered=false;
end
refend=r.cfg.scenario.reference_start+r.cfg.scenario.reference_duration;
ok=abs((r.beta-r.beta_ref)*180/pi)<=.05 & abs(r.beta_dot*180/pi)<=.05;
start=find(r.t>=refend,1);lastbad=find(~ok&r.t>=refend,1,'last');
if ~isempty(lastbad),start=max(start,lastbad+1);end
row.tail_settled_observed=start<=numel(r.t)&&r.t(end)-r.t(min(start,numel(r.t)))>=.2;
if row.tail_settled_observed
 row.tail_settled_entry_s=r.t(start);row.tail_settled_confirmed_s=r.t(start)+.2;
else,row.tail_settled_entry_s=NaN;row.tail_settled_confirmed_s=NaN;end
end

