function [iq,s,d]=step_frame(frame,ref,reported,c,s)
[iq,s,d]=fused_allocator_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.fusion_weight);
end
