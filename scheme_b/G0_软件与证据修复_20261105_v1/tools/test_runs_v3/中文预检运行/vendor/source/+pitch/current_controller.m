function [u,s,info]=current_controller(y,iq_ref,P,s,dt)
% All P parameters are nominal. Applied voltage respects actual reported DC bus.
if isempty(s), s.integral=zeros(2,P.n); end
err=[-y.id;iq_ref-y.iq];
xi=s.integral+dt*[P.Ki_i;P.Ki_i].*err;
we=P.p*y.omega;
raw=[P.Kp_i;P.Kp_i].*err+xi+[-we.*P.Lq.*y.iq;we.*(P.Ld.*y.id+P.psi)];
fac=min(1,(P.Udc/sqrt(3))./max(sqrt(sum(raw.^2,1)),eps)); u=raw.*fac;
s.integral=xi+dt*P.Kaw_i*(u-raw); info.raw=raw; info.saturated=fac<1-1e-12;
end
