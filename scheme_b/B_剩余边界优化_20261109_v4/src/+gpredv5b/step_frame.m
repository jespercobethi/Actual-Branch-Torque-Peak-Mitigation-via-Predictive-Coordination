function [iq,s,z,ms,pred,delta,g]=step_frame(frame,ref,reported,c,s,ms,weight)
[iq,s,z,g]=predictive_velocity_v5b_mex(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s,c.beta_model,c.guard_gain);
[pred,ms,delta]=frozen_msvc_monitor(frame,z(c.diag.TAUHAT),z(c.diag.PREDICTOR_LOAD),z(c.diag.U),c.params,c.model,ms,weight);
end
