function out=task_feasibility(load_estimate,reported,P,blade_speed)
% Necessary NOMINAL static holding condition, not finite-horizon reachability.
assert(isscalar(load_estimate)&&isfinite(load_estimate)&&all(isfinite(reported))&&all(reported>=0));
cap=coord.capacity_bounds(reported,reported,P);
available=cap.upper(:);required=load_estimate;
out=struct('scope','nominal zero-speed zero-id static holding only','required_Nm',required,...
 'lower_Nm',sum(cap.lower),'upper_Nm',sum(available),'margin_Nm',min(sum(available)-required,required-sum(cap.lower)),...
 'finite_horizon_task_certified',false,'physical_machine_capacity_certified',false);
if abs(blade_speed)>.01*pi/180,out.status='MOVING_STATIC_CERTIFICATE_NOT_APPLICABLE';
elseif out.margin_Nm<0,out.status='NOMINAL_STATIC_HOLD_INFEASIBLE';
else,out.status='NOMINAL_STATIC_HOLD_NOT_EXCLUDED';end
end
