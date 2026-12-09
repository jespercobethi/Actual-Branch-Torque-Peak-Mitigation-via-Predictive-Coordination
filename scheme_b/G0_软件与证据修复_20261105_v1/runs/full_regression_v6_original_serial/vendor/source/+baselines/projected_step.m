function [iq,s,d]=projected_step(method,y,ref,reported,P,s,dt)
% Explicit new comparator wrapper; original baselines.step is unchanged.
% Uses nominal limits inside original algorithm, then reported capacity outside.
if isempty(s),s=struct('base',[],'previous',zeros(3,1));end
[raw,s.base,base]=baselines.step(method,y,ref,P,s.base,dt);
Ur=raw(:).*P.N(:).*P.Kt(:);cap=coord.capacity_bounds(reported,reported,P);
f=coord.feasible_set(sum(Ur),s.previous,cap,3e6*ones(3,1),dt);
target=f.rho*f.total+(Ur-mean(Ur));
U=coord.project_box_sum(target,f.lower,f.upper,f.total);
% Add only the missing achieved-total back-calculation to the two original PIs.
if ~strcmp(method,'legacy_v2_adapted')
    s.base.integral=s.base.integral+dt*P.wc*(sum(U)-sum(Ur));
end
s.previous=U;iq=U'./(P.N.*P.Kt);
d=base;d.U_requested=U';d.total_before_projection=sum(Ur);d.total_after_projection=sum(U);
d.reported_share=f.rho';d.slew_relaxed=f.slew_relaxed';
end
