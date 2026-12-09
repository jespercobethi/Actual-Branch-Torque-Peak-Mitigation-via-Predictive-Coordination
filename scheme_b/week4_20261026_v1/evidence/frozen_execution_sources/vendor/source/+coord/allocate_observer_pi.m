function [U,s,d]=allocate_observer_pi(request,previous,cap,P,dt,tauhat,s)
% Version 1: observed branch-torque share PI with common total preserved.
% Inputs are nominal P, measured/observed tauhat, and REPORTED bounds only.
% Kp is dimensionless; Ki and Kaw are in 1/s; integral state is in Nm.
assert(numel(tauhat)==3&&all(isfinite(tauhat(:))),...
    'coord:observerPI:torque','Three finite observed branch torques required');
assert(isfield(P,'torque_pi_kp')&&isfield(P,'torque_pi_ki')&&isfield(P,'torque_pi_kaw'),...
    'coord:observerPI:gains','Explicit versioned PI gains required');
assert(all(isfinite([P.torque_pi_kp P.torque_pi_ki P.torque_pi_kaw]))&&...
    isscalar(P.torque_pi_kp)&&isscalar(P.torque_pi_ki)&&isscalar(P.torque_pi_kaw)&&...
    P.torque_pi_kp>=0&&P.torque_pi_ki>=0&&P.torque_pi_kaw>0&&dt*P.torque_pi_kaw<=1,...
    'coord:observerPI:gains','Kp>=0, Ki>=0, Kaw>0 and dt*Kaw<=1 required; Ki=0 is the zero-feedback feedforward endpoint');
f=coord.feasible_set(request,previous,cap,P.slew,dt);
scale=max(1,max(P.N.*P.Kt.*P.Imax));
if isempty(s)
    ver='observer_torque_pi_v1';
    if isfield(P,'allocation_mode')&&~isempty(P.allocation_mode),ver=P.allocation_mode;end
    s=struct('integral',zeros(3,1),'version',ver);
end
assert(numel(s.integral)==3&&all(isfinite(s.integral)),...
    'coord:observerPI:state','Invalid torque PI integral state');
tauhat=tauhat(:);error=f.rho*sum(tauhat)-tauhat;
trial=s.integral(:)+dt*P.torque_pi_ki*error;
feedforward=f.rho*f.total;target=feedforward+P.torque_pi_kp*error+trial;
fallback=false;failure='';timer=tic;
try
    if P.force_fallback,error('coord:injectedFailure','Injected PI projection fallback');end
    pu=coord.project_box_sum(target/scale,f.lower/scale,f.upper/scale,f.total/scale);
    status='direct_pi_feasible_projection';
catch ME
    fallback=true;failure=[ME.identifier ': ' ME.message];
    pu=coord.project_box_sum(feedforward/scale,f.lower/scale,f.upper/scale,f.total/scale);
    status='feasible_projection_fallback';
end
elapsed=toc(timer);U=pu*scale;
% Track the realized feasible allocation, including box/slew clipping and fallback.
s.integral=trial+dt*P.torque_pi_kaw*(U-target);
s.integral=s.integral-mean(s.integral); % remove floating-point common component
if f.all_unavailable,s.integral=zeros(3,1);end
solver=struct('status',status,'objective',NaN,'active',[],...
    'sum_residual',abs(sum(pu)-f.total/scale),...
    'bound_violation',max([0;f.lower/scale-pu;pu-f.upper/scale]));
assert(all(isfinite(U))&&abs(sum(U)-f.total)<1e-6*scale&&...
    all(U>=f.lower-1e-8*scale)&&all(U<=f.upper+1e-8*scale),...
    'coord:observerPI:output','Invalid torque PI allocation');
d=struct('feasible',f,'solver',solver,'fallback',fallback,'failure',failure,...
    'solve_seconds',elapsed,'scale',scale,'tau_prediction',tauhat,...
    'observed_share_error',error,'unconstrained_target',target,'feedforward',feedforward,...
    'integral_Nm',s.integral,'allocation_mode',s.version,...
    'timing_semantics','Euclidean box/sum projection wall time; not QP solver time');
end
