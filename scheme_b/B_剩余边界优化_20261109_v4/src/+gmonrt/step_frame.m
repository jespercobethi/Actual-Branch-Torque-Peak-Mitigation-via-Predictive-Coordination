function [iq,actor_state,packet,monitor_state,prediction,correction]=step_frame(frame,reference,reported,cache,actor_state,monitor_state,weight)
if actor_state(1)==0
 P=cache.nominal_parameters;
 monitor_state=(P.k.*(frame([1 5 9])'./P.N-frame(13))+P.c.*(frame([2 6 10])'./P.N-frame(14)))';
end
[iq,actor_state,packet,monitor_state,prediction,correction]=gmon.step_frame(frame,reference,reported,cache,actor_state,monitor_state,weight);
end
