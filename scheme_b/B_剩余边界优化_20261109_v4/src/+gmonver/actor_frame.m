function [iq,s,d]=actor_frame(frame,ref,reported,c,s)
[iq,s,d]=frozen_versioned_actor(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s);
end
