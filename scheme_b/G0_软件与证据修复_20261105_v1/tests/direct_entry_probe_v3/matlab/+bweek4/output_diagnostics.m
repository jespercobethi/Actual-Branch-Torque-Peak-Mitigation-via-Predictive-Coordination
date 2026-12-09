function q=output_diagnostics(pred,limit,margin,tolerance)
% Check FINAL executed nominal prediction; no solver or controller state mutation.
assert(isscalar(limit)&&isfinite(limit)&&limit>0&&isscalar(tolerance)&&tolerance>=0);
assert(isequal(size(pred),size(margin))&&all(isfinite([pred(:);margin(:)]))&&all(margin(:)>=0));
q.limit_Nm=limit;q.tolerance_Nm=tolerance;
q.nominal_excess_Nm=max([0;abs(pred(:))-limit]);
q.tightened_excess_Nm=max([0;reshape(abs(pred)+margin-limit,[],1)]);
q.nominal_satisfied=q.nominal_excess_Nm<=tolerance;
q.tightened_satisfied=q.tightened_excess_Nm<=tolerance;
q.checked_inequalities=2*numel(pred);
end
