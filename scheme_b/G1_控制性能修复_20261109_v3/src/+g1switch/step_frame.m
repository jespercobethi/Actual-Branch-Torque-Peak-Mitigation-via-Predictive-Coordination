function [iq,state,diagnostics]=step_frame(frame,reference,reported,cache,state)
% Production numeric interface. All controller decisions AND diagnostic values
% are computed before return; text/legacy-struct presentation belongs to logger.
[iq,state,diagnostics]=g1_handoff_controller_mex(frame(cache.sensor_order),reference,double(reported(:)),cache.params,cache.model,state);
end
