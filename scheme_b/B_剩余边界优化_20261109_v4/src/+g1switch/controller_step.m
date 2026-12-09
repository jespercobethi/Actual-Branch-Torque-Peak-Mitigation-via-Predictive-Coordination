function [iq,s,d]=controller_step(y,ref,reported,P,s,dt,variant,h,o)
if strcmp(variant,'window_cost')
 [iq,s,d]=g1e.controller_step(y,ref,reported,P,s,dt,variant,h,o);return
end
assert(strcmp(variant,'blade_handoff'),'g1native:variant','Only the development-selected behavioral policy is enabled');
if isempty(s)
 if isfield(P,'g1_native_cache'),cache=P.g1_native_cache;else,cache=g1switch.make_cache(P,h,o,variant);end
 s=struct('cache',cache,'vector',zeros(0,1));
end
assert(abs(dt-.001)<1e-12,'g1native:period','Declared controller period is 1ms');
measurement=[y.theta(:);y.omega(:);y.id(:);y.iq(:);y.beta;y.beta_dot];
[iq,s.vector,z]=g1_handoff_controller_mex(measurement,[ref.beta;ref.speed],double(reported(:)),s.cache.params,s.cache.model,s.vector);
d=g1switch.format_diag(z,s.cache,variant);
end
