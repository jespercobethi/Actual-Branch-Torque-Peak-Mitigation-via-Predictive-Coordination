function d=decorate(d,fields,variant,margin)
% Same diagnostic schema for baselines and new methods.
d.w3_variant=variant;d.w3_margin_Nm=margin;
d.w3_recovery_used=false;d.w3_governance_enabled=false;d.w3_governance_delta_Nm=0;
d.w3_base_total_Nm=d.feasible;d.w3_minimum_uniform_slack_Nm=0;d.w3_slack_budget_Nm=0;
d.w3_total_interval_Nm=[NaN NaN];d.w3_interval_computed=false;
d.w3_final_tight_hard_feasible=~d.b_output_infeasible;
d.w3_tightened_excess_Nm=d.b_nominal_output_excess_Nm;
d.w3_relaxed_residual_Nm=0;d.w3_numeric_failure=d.fallback;d.w3_phase1_exit=0;
if ~isempty(fields)
 map={'recovery_used','governance_enabled','governance_delta_Nm','base_total_Nm',...
  'minimum_uniform_slack_Nm','slack_budget_Nm','total_interval_Nm','interval_computed',...
  'final_tight_hard_feasible','tightened_excess_Nm','relaxed_residual_Nm','numeric_failure','phase1_exit'};
 for k=1:numel(map),d.(['w3_' map{k}])=fields.(map{k});end
end
end

