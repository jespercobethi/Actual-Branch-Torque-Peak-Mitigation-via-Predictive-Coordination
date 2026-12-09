function [iq,s,d]=controller_repair(y,ref,reported,P,s,dt,variant,h,o)
% Preserve the frozen common loop, add only a same-state differential allocator.
previous=zeros(3,1);if ~isempty(s),previous=s.previous;end
[iq,s,d]=bweek4.controller_step(y,ref,reported,P,s,dt,'window_cost',h,o);
Ub=d.U_requested(:);d.repair_baseline_U_Nm=Ub';
d.repair_variant=variant;d.repair_total_residual_Nm=0;
d.repair_numeric_failure=false;d.repair_minimax_peak_Nm=NaN;
d.repair_reject='BASELINE';
d.repair_prediction_torque_Nm=d.estimated_branch_torque;
if strcmp(variant,'window_cost'),return;end
assert(ismember(variant,{'fixed_total_minimax','task_first_minimax'}),'repair:variant','Unimplemented candidate');
cap=coord.capacity_bounds(reported,reported,P);
f=coord.feasible_set(d.request,previous,cap,P.slew,dt);
assert(abs(sum(Ub)-f.total)<1e-5);
base=struct('feasible',f,'scale',max(1,max(P.N.*P.Kt.*P.Imax)),...
 'fallback',d.fallback,'failure',d.failure,'solver',struct());
at=d.b_node_predictions;
for j=1:numel(h),at(:,j)=at(:,j)-s.nodes.Btau(:,:,j)*Ub;end
[~,av]=bweek2.predict_nodes(y,d.estimated_branch_torque,-(P.Jbeta+sum(P.J.*P.N.^2))*d.disturbance_accel,P,s.nodes);
if strcmp(variant,'task_first_minimax')
 % Complementary estimate: nominal elastic high-frequency component plus the
 % existing momentum observer's low-frequency component. No true tau/k/J used.
 elastic=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
 if ~isfield(s,'repair_elastic_lowpass'),s.repair_elastic_lowpass=elastic;end
 aa=exp(-P.observer_bandwidth*dt);
 s.repair_elastic_lowpass=aa*s.repair_elastic_lowpass+(1-aa)*elastic;
 fused=d.estimated_branch_torque+elastic-s.repair_elastic_lowpass;
 [at,av]=bweek2.predict_nodes(y,fused,-(P.Jbeta+sum(P.J.*P.N.^2))*d.disturbance_accel,P,s.nodes);
 d.repair_prediction_torque_Nm=fused;
 baseline_peak=at;
 for j=1:numel(h),baseline_peak(:,j)=at(:,j)+s.nodes.Btau(:,:,j)*Ub;end
 if max(abs(baseline_peak),[],'all')<o.activation_peak_fraction*o.limit_Nm
  d.repair_reject='BELOW_PREDECLARED_PEAK_ACTIVATION';return;
 end
end
[U,a]=allocate_fixed_total(Ub,base,P,previous,at,av,s.nodes,o);
s.previous=U;iq=U'./(P.N.*P.Kt);
d.U_requested=U';d.feasible=sum(U);d.shortfall=d.request-sum(U);
d.tau_prediction=a.tau_prediction';d.b_node_predictions=a.node_predictions;
d.b_output_infeasible=a.output_infeasible;d.b_output_fallback=a.output_fallback;
d.solve_seconds=d.solve_seconds+a.solve_seconds;
d.sum_residual=abs(sum(U)-f.total);d.bound_violation=max([0;f.lower-U;U-f.upper]);
checked=bweek4.output_diagnostics(a.node_predictions,o.limit_Nm,zeros(size(at)),.02);
d.b_output_limit_Nm=o.limit_Nm;d.b_nominal_output_excess_Nm=checked.nominal_excess_Nm;
d.w3_tightened_excess_Nm=checked.tightened_excess_Nm;d.w3_final_tight_hard_feasible=checked.tightened_satisfied;
d.w3_numeric_failure=a.minimax_numeric_failure;d.w4_candidate_numerical_failure=a.minimax_numeric_failure;
d.w4_nominal_output_satisfied=checked.nominal_satisfied;d.w4_tightened_output_satisfied=checked.tightened_satisfied;
d.w4_execution_tightened_excess_Nm=checked.tightened_excess_Nm;
d.w4_output_constraints_enforced=false;d.w4_constraint_mode='nominal_minimax_objective_not_safety_enforcement';
effect=bweek4.intervention_metrics(U,Ub,1,.02,.02);
d.w4_vector_intervened=effect.vector_intervened;d.w4_vector_delta_max_Nm=effect.vector_difference_max_Nm;
d.w4_total_intervened=effect.total_intervened;d.w4_blend=double(effect.vector_intervened);
d.w4_admitted=effect.vector_intervened;d.w4_applied_total_change_Nm=sum(U-Ub);
d.w4_base_total_Nm=sum(Ub);d.w4_candidate_total_Nm=sum(U);
d.repair_total_residual_Nm=a.fixed_total_residual_Nm;d.repair_numeric_failure=a.minimax_numeric_failure;
d.repair_reject=a.minimax_reject;
if isfield(a,'minimax_lower_peak_Nm'),d.repair_minimax_peak_Nm=a.minimax_lower_peak_Nm;end
s.w4_previous_prediction=a.node_predictions(:,1);
end
