function x=project_box_sum(target,lo,hi,total)
% Euclidean projection onto a box with sum equality; feasible fallback.
target=target(:); lo=lo(:); hi=hi(:);
assert(all(isfinite([target;lo;hi;total]))&&all(lo<=hi), 'coord:projection','Invalid projection input');
tol=1e-10*max(1,sum(abs([lo;hi])));
assert(total>=sum(lo)-tol&&total<=sum(hi)+tol,'coord:infeasible','Sum outside box');
if abs(total-sum(lo))<tol, x=lo; return; end
if abs(total-sum(hi))<tol, x=hi; return; end
left=min(target-hi)-1; right=max(target-lo)+1;
for k=1:100
    lambda=(left+right)/2; x=max(min(target-lambda,hi),lo);
    if sum(x)>total, left=lambda; else, right=lambda; end
end
x=max(min(target-(left+right)/2,hi),lo);
end
