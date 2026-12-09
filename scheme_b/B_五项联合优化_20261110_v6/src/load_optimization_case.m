function varargout=load_optimization_case(varargin)
% Stable entry; failed v1source is preserved in src/history.
[varargout{1:nargout}]=load_optimization_case_v2(varargin{:});
end
