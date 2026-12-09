function [iq,s,d]=step_frame(frame,ref,reported,c,s)
[iq,s,d]=blade_reversal_guard_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.guard_gain);
end
