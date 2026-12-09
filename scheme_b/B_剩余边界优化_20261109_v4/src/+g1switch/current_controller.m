function [u,s,info]=current_controller(y,iqref,P,s,dt)
assert(isfield(P,'g1_native_cache'),'g1native:fixedParameters','Attach the frozen nominal cache before the current loop');
if isempty(s),s=struct('integral',zeros(2,3));end
[u,s.integral,raw,saturated]=g1_handoff_current_mex([y.omega(:);y.id(:);y.iq(:)],double(iqref(:)),P.g1_native_cache.params,s.integral,dt);
info=struct('raw',raw,'saturated',logical(saturated));
end
