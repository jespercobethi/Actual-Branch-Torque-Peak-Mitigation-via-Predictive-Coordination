function [lower,upper]=forecast_intervals(legacy,point,context,c)
% Numeric outer hull of TWO PRE-FROZEN empirical forecast intervals.
% No true torque, future event, or error outcome is an input.
assert(isequal(size(legacy),[3 5])&&isequal(size(point),[3 5]));
assert(all(isfinite(legacy),'all')&&all(isfinite(point),'all')&&isscalar(context)&&ismember(context,[1 2]));
lower=min(legacy-c.legacy(context,:),point-c.complementary(context,:));
upper=max(legacy+c.legacy(context,:),point+c.complementary(context,:));
end
