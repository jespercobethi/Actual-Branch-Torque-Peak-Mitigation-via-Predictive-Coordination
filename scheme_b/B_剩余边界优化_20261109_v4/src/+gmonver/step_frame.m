function [iq,actor_state,packet,monitor_state,prediction,correction]=step_frame(frame,reference,reported,cache,actor_state,monitor_state,weight)
[iq,actor_state,packet]=gmonver.actor_frame(frame,reference,reported,cache,actor_state);
g=cache.diag;
[prediction,monitor_state,correction]=frozen_versioned_monitor(frame,packet(g.TAUHAT),packet(g.PREDICTOR_LOAD),packet(g.U),cache.params,cache.model,monitor_state,double(weight));
end
