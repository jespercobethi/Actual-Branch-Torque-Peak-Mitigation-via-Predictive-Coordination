function [lower,upper]=calibrated_interval(point,context,c)
% Current causal prediction and context only; no actual/future torque input.
assert(isequal(size(point),[3 5])&&isreal(point)&&all(isfinite(point(:))),'v6interval:Point','Expected a finite3-by-5point forecast');
assert(isscalar(context)&&any(context==[1 2]),'v6interval:Context','Unknown context must not be silently replaced');
margin=c.gamma*c.margins_Nm(context,:);lower=point-margin;upper=point+margin;
end
