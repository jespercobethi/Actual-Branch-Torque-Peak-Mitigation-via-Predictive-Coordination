function [iq,s,d]=controller_step(y,ref,reported,P,s,dt,variant,h,options)
% Exact frozen common-loop equations, with only the allocation branch varied.
% Week-2 baselines are delegated with the correct node vector on every call.
if ismember(variant,{'terminal_frozen','window_cost','w2_peak80','w2_peak60'})
 mapped=variant;
 if strcmp(variant,'w2_peak80'),mapped='peak_nom_80k';end
 if strcmp(variant,'w2_peak60'),mapped='peak_nom_60k';end
 [iq,s,d]=bweek2.controller_step(y,ref,reported,P,s,dt,mapped,h);
 d=bweek3.decorate(d,[],variant,zeros(3,numel(h)));return
end
assert(startsWith(variant,'recover')||startsWith(variant,'govern'));
Jeq=P.Jbeta+sum(P.J.*P.N.^2);
v=(P.Jbeta*y.beta_dot+sum(P.J.*P.N.*y.omega))/Jeq;
Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);
friction=sum(P.b.*P.N.*y.omega)+P.bbeta*y.beta_dot;
if isempty(s)
 nodes=bweek2.predictor_nodes(P,h);
 s=struct('observer',[],'model',nodes.legacy,'nodes',nodes,'z1',v,'z2',0,...
  'previous',zeros(3,1),'authority',1,'beta_g',y.beta,'vg',0);
end
[tauhat,s.observer]=coord.momentum_observer(y,P,s.observer,dt);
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
ip=reported;if ~P.use_capacity,ip=P.Imax;end
cap=coord.capacity_bounds(ip,ip,P);
[atN,avN]=bweek2.predict_nodes(y,tauhat,-Jeq*s.z2,P,s.nodes);
limit=options.limit_Nm;govern=startsWith(variant,'govern');
[U,alloc]=bweek3.recover_allocate(request,s.previous,cap,P,dt,atN,avN,s.nodes,limit,options.margin_Nm,govern);
short=abs(request-alloc.feasible.total);
alpha=max(0,1-short/max(abs(request),100));
s.authority=s.authority+dt/P.governor_recovery*(alpha-s.authority);
s.previous=U;iq=U'./(P.N.*P.Kt);
d=struct('U_requested',U','estimated_branch_torque',tauhat,'vref',vref,...
 'request',request,'feasible',alloc.feasible.total,'rho',alloc.feasible.rho',...
 'shortfall',request-alloc.feasible.total,'fallback',alloc.fallback,'failure',alloc.failure,...
 'slew_relaxed',alloc.feasible.slew_relaxed','tau_prediction',alloc.tau_prediction',...
 'sum_residual',alloc.solver.sum_residual*alloc.scale,'bound_violation',alloc.solver.bound_violation*alloc.scale,...
 'solve_seconds',alloc.solve_seconds,'beta_governed',s.beta_g,'authority',s.authority,...
 'disturbance_accel',s.z2,'b_node_predictions',alloc.node_predictions,...
 'b_output_infeasible',alloc.output_infeasible,'b_output_fallback',alloc.output_fallback,...
 'b_nominal_output_excess_Nm',alloc.nominal_output_excess_Nm,...
 'b_output_limit_Nm',limit,'b_constraint_count',alloc.constraint_count,'b_variant',variant,...
 'b_current_estimated_excess_Nm',max([0;abs(tauhat(:))-limit]));
d=bweek3.decorate(d,alloc,variant,options.margin_Nm);
end

