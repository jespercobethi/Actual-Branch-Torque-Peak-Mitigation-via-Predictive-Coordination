function [x,info]=solve_box_qp(H,g,lo,hi,total)
% Exact active-face enumeration for three-variable strictly convex QP.
% min 0.5*x'*H*x+g'*x, lo<=x<=hi, ones'*x=total.
g=g(:); lo=lo(:); hi=hi(:);
assert(isequal(size(H),[3 3])&&numel(g)==3&&numel(lo)==3&&numel(hi)==3,...
    'coord:dimension','Only 3-variable QP supported');
assert(all(isfinite([H(:);g;lo;hi;total]))&&all(lo<=hi),'coord:qp','Invalid QP');
assert(norm(H-H','fro')<1e-10,'coord:hessian','H must be symmetric');
[~,pd]=chol(H); assert(pd==0,'coord:hessian','H must be positive definite');
assert(total>=sum(lo)-1e-9&&total<=sum(hi)+1e-9,'coord:infeasible','Infeasible total');
best=Inf; x=[]; active=[];
for code=0:26
    state=mod(floor(code./[1;3;9]),3); % 0 free, 1 lower, 2 upper
    free=find(state==0); fixed=find(state~=0); candidate=zeros(3,1);
    candidate(state==1)=lo(state==1); candidate(state==2)=hi(state==2);
    if isempty(free)
        if abs(sum(candidate)-total)>1e-8, continue; end
    else
        K=[H(free,free) ones(numel(free),1);ones(1,numel(free)) 0];
        b=[-g(free)-H(free,fixed)*candidate(fixed); total-sum(candidate(fixed))];
        solution=K\b; candidate(free)=solution(1:numel(free));
    end
    if any(candidate<lo-1e-9)||any(candidate>hi+1e-9)||abs(sum(candidate)-total)>1e-8, continue; end
    value=.5*candidate'*H*candidate+g'*candidate;
    if value<best, best=value; x=candidate; active=state; end
end
assert(~isempty(x),'coord:noSolution','No feasible active face found');
info=struct('status','optimal_active_face','objective',best,'active',active,...
    'sum_residual',abs(sum(x)-total),'bound_violation',max([0;lo-x;x-hi]));
end
