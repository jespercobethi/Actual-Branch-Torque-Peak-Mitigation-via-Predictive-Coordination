function [x,value,flag]=verified_lp(c,A,b,E,e,lo,hi)
% Solver-path repair only. Eliminate unconstrained zero columns analytically,
% then accept a solver result only after objective/feasibility checks.
c=c(:);lo=lo(:);hi=hi(:);b=b(:);e=e(:);n=numel(c);
if isempty(A),A=zeros(0,n);end
if isempty(E),E=zeros(0,n);end
free=all([A;E]==0,1)';keep=~free;x=zeros(n,1);
positive=free&c>0;negative=free&c<0;neutral=free&c==0;
x(positive)=lo(positive);x(negative)=hi(negative);x(neutral)=max(lo(neutral),min(hi(neutral),0));
assert(all(isfinite(x(free))),'bweek3:unbounded','Unbounded unconstrained LP variable');
if ~any(keep)
 value=c'*x;flag=1;
 if max([0;-b;abs(e);lo-x;x-hi])>5e-8,flag=-2;end
 return
end
constant=c(free)'*x(free);flag=-99;value=NaN;
for algorithm={'dual-simplex','interior-point'}
 try
  opt=optimoptions('linprog','Display','none','Algorithm',algorithm{1},'ConstraintTolerance',1e-9,'OptimalityTolerance',1e-9);
  [v,f,code]=linprog(c(keep),A(:,keep),b,E(:,keep),e,lo(keep),hi(keep),opt);
  if code<=0||isempty(v)||any(~isfinite(v)),continue;end
  candidate=x;candidate(keep)=v;
  residual=max([0;A*candidate-b;abs(E*candidate-e);lo-candidate;candidate-hi]);
  if residual<=5e-8&&abs(c'*candidate-(f+constant))<=5e-8
   x=candidate;value=c'*x;flag=code;return
  end
 catch
  % A failed path is not accepted; the next path must pass the same checks.
 end
end
x=[];
end
