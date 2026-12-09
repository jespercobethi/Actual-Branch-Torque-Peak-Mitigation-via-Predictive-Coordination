function batch_entry(varargin)
% Explicitly reject the experimental function/evalin launch route.
error('g0:RejectedFunctionEntry','Function/evalin batch wrappers are excluded after native exit failures. Use direct base-level -batch commands.');
end
