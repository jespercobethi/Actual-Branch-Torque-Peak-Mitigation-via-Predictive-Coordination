function [iq,s,d]=controller_step(y,ref,reported,P,s,dt)
% Strict interface: observed measurements, reference, REPORTED limits, nominal P.
Jeq=P.Jbeta+sum(P.J.*P.N.^2);
v=(P.Jbeta*y.beta_dot+sum(P.J.*P.N.*y.omega))/Jeq;
Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);
friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
if isempty(s)
    s=struct('observer',[],'model',coord.predictor(P),'z1',v,'z2',0,...
        'previous',zeros(3,1),'authority',1,'beta_g',y.beta,'vg',0);
end
[tauhat,s.observer]=coord.momentum_observer(y,P,s.observer,dt);
% Realized input to ESO, including when a drive report is delayed.
innovation=v-s.z1;
s.z1=s.z1+dt*(s.z2+(sum(Ua)-friction)/Jeq+2*P.common_wo*innovation);
s.z2=s.z2+dt*P.common_wo^2*innovation;
authority=s.authority;if ~P.use_antiwindup,authority=1;end
vg_target=authority*max(min(ref.speed+P.governor_gain*(ref.beta-s.beta_g),P.max_pitch_rate),-P.max_pitch_rate);
vg=s.vg+max(min(vg_target-s.vg,P.governor_accel*dt),-P.governor_accel*dt);
s.beta_g=s.beta_g+dt*vg;
if P.use_antiwindup,s.beta_g=s.beta_g+dt*P.governor_gain*(1-authority)*(y.beta-s.beta_g);end
accel=(vg-s.vg)/dt;s.vg=vg;
vref=max(min(vg+P.position_gain*(s.beta_g-y.beta),P.max_pitch_rate),-P.max_pitch_rate);
request=Jeq*(accel+P.common_wc*(vref-s.z1)-s.z2)+friction;
ip=reported; if ~P.use_capacity,ip=P.Imax;end
cap=coord.capacity_bounds(ip,ip,P);
if isfield(P,'allocation_mode')&&ismember(P.allocation_mode,{'observer_torque_pi_v1','observer_torque_pi_v2_ext'})
    if ~isfield(s,'allocation_pi'),s.allocation_pi=[];end
    [U,s.allocation_pi,alloc]=coord.allocate_observer_pi(request,s.previous,cap,P,dt,tauhat,s.allocation_pi);
elseif isfield(P,'allocation_mode')&&strcmp(P.allocation_mode,'capacity_feedforward_v3')
    [U,alloc]=coord.allocate_capacity_feedforward(request,s.previous,cap,P,dt);
else
    [at,av]=coord.predict_state(y,tauhat,-Jeq*s.z2,P,s.model);
    [U,alloc]=coord.allocate_dynamic(request,s.previous,cap,P,dt,at,av,s.model);
end
short=abs(request-alloc.feasible.total);
alpha=max(0,1-short/max(abs(request),100));
s.authority=s.authority+dt/P.governor_recovery*(alpha-s.authority);
s.previous=U; iq=U'./(P.N.*P.Kt);
d=struct('U_requested',U','estimated_branch_torque',tauhat,'vref',vref,...
    'request',request,'feasible',alloc.feasible.total,'rho',alloc.feasible.rho',...
    'shortfall',request-alloc.feasible.total,'fallback',alloc.fallback,'failure',alloc.failure,...
    'slew_relaxed',alloc.feasible.slew_relaxed','tau_prediction',alloc.tau_prediction',...
    'sum_residual',alloc.solver.sum_residual*alloc.scale,'bound_violation',alloc.solver.bound_violation*alloc.scale,...
    'solve_seconds',alloc.solve_seconds,'beta_governed',s.beta_g,'authority',s.authority,...
    'disturbance_accel',s.z2);
if isfield(P,'allocation_mode')&&ismember(P.allocation_mode,{'observer_torque_pi_v1','observer_torque_pi_v2_ext'})
    d.observed_share_error=alloc.observed_share_error';
    d.torque_pi_integral_Nm=alloc.integral_Nm';
    d.allocation_mode=alloc.allocation_mode;
    d.solve_timing_semantics=alloc.timing_semantics;
end
if isfield(P,'allocation_mode')&&strcmp(P.allocation_mode,'capacity_feedforward_v3')
    d.allocation_mode=alloc.allocation_mode;
    d.allocation_memory=alloc.allocation_memory;
    d.solve_timing_semantics=alloc.timing_semantics;
end
end
