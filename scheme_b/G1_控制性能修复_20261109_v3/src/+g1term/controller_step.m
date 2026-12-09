function [iq,s,d]=controller_step(y,ref,reported,P,s,dt,variant,h,o)
if strcmp(variant,'window_cost')
 [iq,s,d]=bweek4.controller_step(y,ref,reported,P,s,dt,'window_cost',h,o);
 d.g1_activation=0;d.g1_fast_load_estimate_Nm=NaN;d.g1_base_request_Nm=d.request;
 d.g1_new_request_Nm=d.request;d.g1_damping_Nm=zeros(1,3);d.g1_vector_change_Nm=zeros(1,3);d.g1_shape_delay_s=0;d.g1_shaped_total_Nm=d.feasible;d.g1_credit_Nms=0;d.g1_raw_cap_total_Nm=d.feasible;d.g1_blade_accel_est_rad_s2=NaN;d.g1_blade_load_est_Nm=NaN;return
end
assert(ismember(variant,{'blade_terminal'}));
J=P.Jbeta+sum(P.J.*P.N.^2);v=(P.Jbeta*y.beta_dot+sum(P.J.*P.N.*y.omega))/J;
Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);
friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
previous_prediction=[];previous_vg=0;step=1;
if isempty(s)
 nodes=bweek2.predictor_nodes(P,h);s=struct('observer',[],'model',nodes.legacy,'nodes',nodes,...
 'z1',v,'z2',0,'fast_z1',v,'fast_z2',0,'credit_Nms',0,'ever_high',false,'terminal_on',false,'terminal_blend',0,'previous',zeros(3,1),'authority',1,'beta_g',y.beta,'vg',0);
else
 previous_vg=s.vg;
 if isfield(s,'w4_previous_prediction'),previous_prediction=s.w4_previous_prediction;step=s.w4_step+1;end
end
[tauhat,s.observer]=coord.momentum_observer(y,P,s.observer,dt);
innovation=v-s.z1;
s.z1=s.z1+dt*(s.z2+(sum(Ua)-friction)/J+2*P.common_wo*innovation);
s.z2=s.z2+dt*P.common_wo^2*innovation;
% Fast support estimate uses only measured history and nominal mechanics.
elastic=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
index=2;
window=max(1,round(o.blade_window_s(index)/dt));
if ~isfield(s,'blade_history')
 s.blade_history=repmat(y.beta_dot,window,1);s.elastic_lpf=elastic;
 s.blade_load=0;s.mode_on=false;s.activation=0;
end
accel_est=(y.beta_dot-s.blade_history(end))/(window*dt);
s.blade_history=[y.beta_dot;s.blade_history(1:end-1)];
aa=exp(-P.observer_bandwidth*dt);s.elastic_lpf=aa*s.elastic_lpf+(1-aa)*elastic;
fused_tau=tauhat+elastic-s.elastic_lpf;
load_raw=sum(fused_tau)-P.Jbeta*accel_est-P.bbeta*y.beta_dot;
al=exp(-o.blade_load_bandwidth(index)*dt);s.blade_load=al*s.blade_load+(1-al)*load_raw;
cap=coord.capacity_bounds(reported,reported,P);
support=s.blade_load+friction;util=abs(support)/max(sum(cap.upper),1);
if util>=o.util_start,s.mode_on=true;elseif util<=o.util_off,s.mode_on=false;end
s.activation=s.activation+max(-dt/o.activation_ramp_s,min(dt/o.activation_ramp_s,double(s.mode_on)-s.activation));
activation=max(0,min(1,s.activation));
if s.mode_on,s.ever_high=true;end
terminal_error=ref.beta-y.beta;
terminal_band=min(o.terminal_exit_multiplier*o.terminal_band_rad,max(o.terminal_band_rad,y.beta_dot^2/P.governor_accel+o.terminal_stopping_lag_s*abs(y.beta_dot)));
if abs(ref.speed)>o.terminal_ref_speed_tol||util>=o.util_start||abs(terminal_error)>o.terminal_exit_multiplier*o.terminal_band_rad
 s.terminal_on=false;
elseif s.ever_high&&util<=o.util_off&&abs(terminal_error)<=terminal_band&&terminal_error*y.beta_dot>=0
 s.terminal_on=true;
end
s.terminal_blend=s.terminal_blend+max(-dt/o.terminal_ramp,min(dt/o.terminal_ramp,double(s.terminal_on)-s.terminal_blend));
terminal_blend=max(0,min(1,s.terminal_blend));
authority=s.authority;if ~P.use_antiwindup,authority=1;end
vg_target=authority*max(min(ref.speed+P.governor_gain*(ref.beta-s.beta_g),P.max_pitch_rate),-P.max_pitch_rate);
vg=s.vg+max(min(vg_target-s.vg,P.governor_accel*dt),-P.governor_accel*dt);
s.beta_g=s.beta_g+dt*vg;
if P.use_antiwindup,s.beta_g=s.beta_g+dt*P.governor_gain*(1-authority)*(y.beta-s.beta_g);end
accel=(vg-s.vg)/dt;s.vg=vg;
vref=max(min(vg+P.position_gain*(s.beta_g-y.beta),P.max_pitch_rate),-P.max_pitch_rate);
base_request=J*(accel+P.common_wc*(vref-s.z1)-s.z2)+friction;
z2command=s.z2+activation*(-s.blade_load/J-s.z2);
request=J*(accel+P.common_wc*(vref-s.z1)-z2command)+friction;
terminal_accel=o.terminal_omega^2*terminal_error-2*o.terminal_omega*y.beta_dot-o.terminal_excess_gain*sign(y.beta_dot)*max(0,abs(y.beta_dot)-o.terminal_omega*abs(terminal_error));
terminal_accel=max(-P.governor_accel,min(P.governor_accel,terminal_accel));
terminal_request=s.blade_load+friction+J*terminal_accel;
request=(1-terminal_blend)*request+terminal_blend*terminal_request;
predictor_load=(1-terminal_blend)*(-J*z2command)+terminal_blend*s.blade_load;
damping=zeros(3,1);
[at0,av0]=bweek2.predict_nodes(y,tauhat,-J*s.z2,P,s.nodes);
[Ub,base]=bweek2.allocate_window(base_request,s.previous,cap,P,dt,at0,av0,s.nodes,Inf);
if ~isfield(s,'shape_delay')
 mm=sum(P.J.*P.N.^2);wn=sqrt(sum(P.k)*(1/mm+1/P.Jbeta));
 zeta=sum(P.c)*(1/mm+1/P.Jbeta)/(2*wn);assert(zeta>0&&zeta<1);
 delay=max(1,round(pi/(wn*sqrt(1-zeta^2))/dt));
 K=exp(-zeta*pi/sqrt(1-zeta^2));
 s.shape_delay=delay;s.shape_K=K;
 s.shape_history=repmat(base.feasible.total,2*delay+1,1);
end
[at,av]=bweek2.predict_nodes(y,tauhat,predictor_load,P,s.nodes);
if activation==0&&terminal_blend==0,undamped=base;
else,[Uundamped,undamped]=bweek2.allocate_window(request,s.previous,cap,P,dt,at,av,s.nodes,Inf);end
% Capacity clip BEFORE the shaper; physical slew is enforced only AFTER it.
raw_cap_total=max(sum(cap.lower),min(sum(cap.upper),request));
s.shape_history=[raw_cap_total;s.shape_history(1:end-1)];
if terminal_blend>0,U=Uundamped;a=undamped;
elseif activation==0,U=Ub;a=base;
else
 K=s.shape_K;delay=s.shape_delay;
 shaped=([1 K]/(1+K))*s.shape_history([1 1+delay]);
 shaped=(1-activation)*base.feasible.total+activation*shaped;
 if true
  reserve=J*o.credit_reserve_speed_deg_s*pi/180;
  lower_total=base.feasible.total-max(0,s.credit_Nms-reserve)/dt;
  upper_total=base.feasible.total+(J*P.max_pitch_rate-s.credit_Nms)/dt;
  shaped=max(lower_total,min(upper_total,shaped));
 end
 shaped=max(sum(base.feasible.lower),min(sum(base.feasible.upper),shaped));
 [U,a]=bweek2.allocate_window(shaped,s.previous,cap,P,dt,at,av,s.nodes,Inf);
 if true
  credit=s.credit_Nms+dt*(a.feasible.total-base.feasible.total);
  assert(credit>=-1e-7&&credit<=J*P.max_pitch_rate+1e-7,'g1:budget','Command impulse budget violated');
  s.credit_Nms=max(0,min(J*P.max_pitch_rate,credit));
 end
end
% Preserve the frozen feasible-total feedback exactly. Summing a numerically
% reconstructed QP vector can introduce roundoff into otherwise inactive loops.
alpha=max(0,1-abs(request-undamped.feasible.total)/max(abs(request),100));
s.authority=s.authority+dt/P.governor_recovery*(alpha-s.authority);s.previous=U;iq=U'./(P.N.*P.Kt);
d=struct('U_requested',U','estimated_branch_torque',tauhat,'vref',vref,'request',request,'feasible',sum(U),...
 'rho',a.feasible.rho','shortfall',request-sum(U),'fallback',a.fallback,'failure',a.failure,...
 'slew_relaxed',a.feasible.slew_relaxed','tau_prediction',a.tau_prediction','sum_residual',abs(sum(U)-a.feasible.total),...
 'bound_violation',max([0;a.feasible.lower-U;U-a.feasible.upper]),'solve_seconds',a.solve_seconds+base.solve_seconds,...
 'beta_governed',s.beta_g,'authority',s.authority,'disturbance_accel',s.z2,'b_node_predictions',a.node_predictions,...
 'b_output_infeasible',false,'b_output_fallback',false,'b_nominal_output_excess_Nm',0,'b_output_limit_Nm',o.limit_Nm,...
 'b_constraint_count',0,'b_variant',variant,'b_current_estimated_excess_Nm',max([0;abs(tauhat(:))-o.limit_Nm]));
d=bweek3.decorate(d,[],variant,zeros(3,numel(h)));
q=bweek4.context(y,ref,P,tauhat,s.z2,previous_prediction,reported,o.guard);
check=bweek4.output_diagnostics(a.node_predictions,o.limit_Nm,zeros(size(a.node_predictions)),.02);
effect=bweek4.intervention_metrics(U,Ub,1,.02,.02);
d.w4_context=q.id;d.w4_raw_error_deg=q.raw_error_deg;d.w4_speed_deg_s=q.speed_deg_s;
d.w4_support_estimate_Nm=q.support_Nm;d.w4_support_capacity_Nm=q.capacity_Nm;d.w4_support_utilization=q.utilization;
d.w4_consistency_residual_Nm=q.consistency_Nm;d.w4_margin_Nm=zeros(3,numel(h));
d.w4_reference_vg=vg;d.w4_reference_accel=(vg-previous_vg)/dt;
d.w4_candidate_total_Nm=sum(U);d.w4_candidate_slack_Nm=NaN;d.w4_base_total_Nm=sum(Ub);
d.w4_blend=activation;d.w4_admitted=effect.vector_intervened;
d.w4_task_block=false;d.w4_monitor_block=false;d.w4_velocity_budget_active=false;
d.w4_applied_total_change_Nm=sum(U-Ub);d.w4_execution_tightened_excess_Nm=check.tightened_excess_Nm;
d.w4_candidate_numerical_failure=a.fallback;d.w4_allocator_limit_Nm=Inf;
d.b_nominal_output_excess_Nm=check.nominal_excess_Nm;d.w3_tightened_excess_Nm=check.tightened_excess_Nm;
d.w3_final_tight_hard_feasible=check.tightened_satisfied&&~a.fallback;
d.w4_nominal_output_satisfied=check.nominal_satisfied;d.w4_tightened_output_satisfied=check.tightened_satisfied;
d.w4_checked_constraint_count=check.checked_inequalities;d.w4_output_constraints_requested=false;d.w4_output_constraints_enforced=false;
d.w4_constraint_mode='checked_not_enforced';d.w4_total_intervened=effect.total_intervened;
d.w4_vector_intervention_known=true;d.w4_vector_intervened=effect.vector_intervened;d.w4_vector_delta_max_Nm=effect.vector_difference_max_Nm;
d.w4_vector_tolerance_Nm=.02;d.w4_total_tolerance_Nm=.02;d.w4_diagnostic_schema='G1_v2';
d.g1_activation=activation;d.g1_fast_load_estimate_Nm=support;d.g1_base_request_Nm=base_request;
d.g1_new_request_Nm=request;d.g1_damping_Nm=damping';d.g1_vector_change_Nm=(U-Ub)';
d.g1_shape_delay_s=s.shape_delay*dt;d.g1_shaped_total_Nm=a.feasible.total;d.g1_credit_Nms=s.credit_Nms;d.g1_raw_cap_total_Nm=raw_cap_total;d.g1_predictor_load_Nm=predictor_load;d.g1_terminal_blend=terminal_blend;d.g1_terminal_accel_rad_s2=terminal_accel;d.g1_terminal_request_Nm=terminal_request;d.g1_ever_high=s.ever_high;d.g1_credit_account_active=activation>0&&terminal_blend==0;d.g1_blade_accel_est_rad_s2=accel_est;d.g1_blade_load_est_Nm=s.blade_load;
s.w4_previous_prediction=a.node_predictions(:,1);s.w4_step=step;
end
