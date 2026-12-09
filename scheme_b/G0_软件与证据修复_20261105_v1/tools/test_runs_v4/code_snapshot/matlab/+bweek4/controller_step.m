function [iq,s,d]=controller_step(y,ref,reported,P,s,dt,variant,h,o)
previous_prediction=[];previous_vg=0;step=1;
if ~isempty(s)
 previous_vg=s.vg;
 if isfield(s,'w4_previous_prediction'),previous_prediction=s.w4_previous_prediction;step=s.w4_step+1;end
end
extra=struct('candidate_total_Nm',NaN,'candidate_slack_Nm',NaN,'blend',0,'admitted',false,...
 'monitor_block',false,'task_block',false,'velocity_budget_active',false,'base_total_Nm',NaN);
if ismember(variant,{'window_cost','govern_full'})
 mapped='window_cost';if strcmp(variant,'govern_full'),mapped='govern_empirical';end
 [iq,s,d]=bweek3.controller_step(y,ref,reported,P,s,dt,mapped,h,o);
 extra.base_total_Nm=d.w3_base_total_Nm;
 if strcmp(variant,'govern_full'),extra.candidate_total_Nm=d.feasible;extra.blend=1;extra.admitted=abs(d.w3_governance_delta_Nm)>.02;extra.candidate_slack_Nm=d.w3_minimum_uniform_slack_Nm;end
 q=bweek4.context(y,ref,P,d.estimated_branch_torque,d.disturbance_accel,previous_prediction,reported,o.guard);margin=o.margin_Nm;
else
 J=P.Jbeta+sum(P.J.*P.N.^2);v=(P.Jbeta*y.beta_dot+sum(P.J.*P.N.*y.omega))/J;
 Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
 if isempty(s)
  nodes=bweek2.predictor_nodes(P,h);s=struct('observer',[],'model',nodes.legacy,'nodes',nodes,'z1',v,'z2',0,...
   'previous',zeros(3,1),'authority',1,'beta_g',y.beta,'vg',0);
 end
 [tauhat,s.observer]=coord.momentum_observer(y,P,s.observer,dt);innovation=v-s.z1;
 s.z1=s.z1+dt*(s.z2+(sum(Ua)-friction)/J+2*P.common_wo*innovation);s.z2=s.z2+dt*P.common_wo^2*innovation;
 authority=s.authority;if ~P.use_antiwindup,authority=1;end
 vg_target=authority*max(min(ref.speed+P.governor_gain*(ref.beta-s.beta_g),P.max_pitch_rate),-P.max_pitch_rate);
 vg=s.vg+max(min(vg_target-s.vg,P.governor_accel*dt),-P.governor_accel*dt);
 s.beta_g=s.beta_g+dt*vg;
 if P.use_antiwindup,s.beta_g=s.beta_g+dt*P.governor_gain*(1-authority)*(y.beta-s.beta_g);end
 accel=(vg-s.vg)/dt;s.vg=vg;
 if strcmp(variant,'reference_replay')
  s.beta_g=o.replay.beta(step);s.vg=o.replay.vg(step);vg=s.vg;accel=o.replay.accel(step);
 end
 vref=max(min(vg+P.position_gain*(s.beta_g-y.beta),P.max_pitch_rate),-P.max_pitch_rate);
 request=J*(accel+P.common_wc*(vref-s.z1)-s.z2)+friction;
 if strcmp(variant,'request_replay'),request=o.replay.request(step);end
 ip=reported;if ~P.use_capacity,ip=P.Imax;end
 cap=coord.capacity_bounds(ip,ip,P);[at,av]=bweek2.predict_nodes(y,tauhat,-J*s.z2,P,s.nodes);
 q=bweek4.context(y,ref,P,tauhat,s.z2,previous_prediction,reported,o.guard);margin=o.margin_Nm;
 if contains(variant,'context'),margin=repmat(o.context_margin(q.id,:),3,1);end
 [Ub,base]=bweek2.allocate_window(request,s.previous,cap,P,dt,at,av,s.nodes,Inf);
 [Uc,candidate]=bweek3.recover_allocate(request,s.previous,cap,P,dt,at,av,s.nodes,o.limit_Nm,margin,true);
 extra.base_total_Nm=base.feasible.total;extra.candidate_total_Nm=candidate.feasible.total;extra.candidate_slack_Nm=candidate.minimum_uniform_slack_Nm;
 U=Uc;alloc=candidate;blend=1;
 if strcmp(variant,'shadow'),U=Ub;alloc=base;blend=0;end
 if startsWith(variant,'guard')
  extra.task_block=q.task_block;
  extra.monitor_block=strcmp(variant,'guard_context')&&isfinite(q.consistency_Nm)&&q.consistency_Nm>o.monitor_threshold(q.id);
  if extra.task_block||extra.monitor_block||candidate.numeric_failure,blend=0;
  else
   delta=Uc-Ub;scale=base.scale;
   blend=min(1,o.guard.max_fraction_of_base_total_change*max(abs(sum(Ub)),.01*scale)/max(abs(sum(delta)),eps));
   Cmom=[zeros(1,4) (P.J.*P.N.^2)/J P.Jbeta/J zeros(1,3)];
   for jj=1:numel(h)
    dv=Cmom*s.nodes.Gamma(:,:,jj)*delta;
    if dv<0,blend=min(blend,(o.guard.nominal_common_velocity_degradation_deg_s*pi/180)/(-dv));end
   end
   extra.velocity_budget_active=blend<1;
  end
  U=Ub+blend*(Uc-Ub);alloc=base;alloc.feasible.total=sum(U);alloc.feasible.request_shortfall=request-sum(U);
  alloc.node_predictions=at;for jj=1:numel(h),alloc.node_predictions(:,jj)=at(:,jj)+s.nodes.Btau(:,:,jj)*U;end
  alloc.tau_prediction=alloc.node_predictions(:,end);
  alloc.solver.sum_residual=0;alloc.solver.bound_violation=max([0;alloc.feasible.lower-U;U-alloc.feasible.upper])/alloc.scale;
 end
 extra.blend=blend;extra.admitted=blend>0&&abs(sum(U)-sum(Ub))>.02;
 feedback_total=alloc.feasible.total;if strcmp(variant,'authority_base'),feedback_total=candidate.base_total_Nm;end
 alpha=max(0,1-abs(request-feedback_total)/max(abs(request),100));
 s.authority=s.authority+dt/P.governor_recovery*(alpha-s.authority);s.previous=U;iq=U'./(P.N.*P.Kt);
 d=struct('U_requested',U','estimated_branch_torque',tauhat,'vref',vref,'request',request,'feasible',alloc.feasible.total,...
  'rho',alloc.feasible.rho','shortfall',request-alloc.feasible.total,'fallback',alloc.fallback,'failure',alloc.failure,...
  'slew_relaxed',alloc.feasible.slew_relaxed','tau_prediction',alloc.tau_prediction','sum_residual',alloc.solver.sum_residual*alloc.scale,...
  'bound_violation',alloc.solver.bound_violation*alloc.scale,'solve_seconds',alloc.solve_seconds,'beta_governed',s.beta_g,'authority',s.authority,...
  'disturbance_accel',s.z2,'b_node_predictions',alloc.node_predictions,'b_output_infeasible',alloc.output_infeasible,...
  'b_output_fallback',alloc.output_fallback,'b_nominal_output_excess_Nm',alloc.nominal_output_excess_Nm,...
  'b_output_limit_Nm',alloc.limit_Nm,'b_constraint_count',alloc.constraint_count,'b_variant',variant,...
  'b_current_estimated_excess_Nm',max([0;abs(tauhat(:))-o.limit_Nm]));
 if startsWith(variant,'guard')||strcmp(variant,'shadow'),d=bweek3.decorate(d,[],variant,margin);d.w3_minimum_uniform_slack_Nm=NaN;
 else,d=bweek3.decorate(d,alloc,variant,margin);end
end
d.w4_context=q.id;d.w4_raw_error_deg=q.raw_error_deg;d.w4_speed_deg_s=q.speed_deg_s;
d.w4_support_estimate_Nm=q.support_Nm;d.w4_support_capacity_Nm=q.capacity_Nm;d.w4_support_utilization=q.utilization;
d.w4_consistency_residual_Nm=q.consistency_Nm;d.w4_margin_Nm=margin;
d.w4_reference_vg=s.vg;d.w4_reference_accel=(s.vg-previous_vg)/dt;
d.w4_candidate_total_Nm=extra.candidate_total_Nm;d.w4_candidate_slack_Nm=extra.candidate_slack_Nm;
d.w4_base_total_Nm=extra.base_total_Nm;d.w4_blend=extra.blend;d.w4_admitted=extra.admitted;
d.w4_task_block=extra.task_block;d.w4_monitor_block=extra.monitor_block;d.w4_velocity_budget_active=extra.velocity_budget_active;
d.w4_applied_total_change_Nm=d.feasible-extra.base_total_Nm;
d.w4_execution_tightened_excess_Nm=max([0;reshape(abs(d.b_node_predictions)+margin-o.limit_Nm,[],1)]);
d.w4_candidate_numerical_failure=false;if exist('candidate','var'),d.w4_candidate_numerical_failure=candidate.numeric_failure;end
% G0 reporting repair: evaluate the final executed prediction, not the base allocator.
checked=bweek4.output_diagnostics(d.b_node_predictions,o.limit_Nm,margin,o.diagnostics.output_tolerance_Nm);
d.w4_allocator_limit_Nm=d.b_output_limit_Nm;
d.b_output_limit_Nm=checked.limit_Nm;
d.b_nominal_output_excess_Nm=checked.nominal_excess_Nm;
d.w3_tightened_excess_Nm=checked.tightened_excess_Nm;
d.w3_final_tight_hard_feasible=checked.tightened_satisfied&&~d.w3_numeric_failure;
d.w4_nominal_output_satisfied=checked.nominal_satisfied;
d.w4_tightened_output_satisfied=checked.tightened_satisfied;
d.w4_checked_constraint_count=checked.checked_inequalities;
d.w4_output_constraints_requested=~strcmp(variant,'window_cost')&&~strcmp(variant,'shadow');
d.w4_output_constraints_enforced=false;
d.w4_constraint_mode='checked_not_enforced';
if ismember(variant,{'govern_full','authority_base','reference_replay','request_replay'})
 d.w4_constraint_mode='candidate_uniform_slack';
 d.w4_output_constraints_enforced=~d.w3_numeric_failure&&d.w3_minimum_uniform_slack_Nm<=o.diagnostics.output_tolerance_Nm;
end
d.w4_total_intervened=extra.admitted; % Retain legacy total-change semantics.
d.w4_vector_intervention_known=true;d.w4_vector_intervened=false;d.w4_vector_delta_max_Nm=0;
if exist('Ub','var')
 effect=bweek4.intervention_metrics(U,Ub,extra.blend,o.diagnostics.vector_tolerance_Nm,o.diagnostics.total_tolerance_Nm);
 d.w4_vector_intervened=effect.vector_intervened;d.w4_vector_delta_max_Nm=effect.vector_difference_max_Nm;
elseif strcmp(variant,'govern_full')
 % A vector baseline is unavailable on this delegate path; never misreport unknown as zero.
 d.w4_vector_intervention_known=false;d.w4_vector_delta_max_Nm=NaN;
end
d.w4_vector_tolerance_Nm=o.diagnostics.vector_tolerance_Nm;d.w4_total_tolerance_Nm=o.diagnostics.total_tolerance_Nm;
d.w4_diagnostic_schema='G0_v1';

s.w4_previous_prediction=d.b_node_predictions(:,1);s.w4_step=step;
end
