function [u,info]=solve_poly_qp3(H,g,lo,hi,total,A,b)
% Standard equality elimination + convex polygon clipping, not a new solver claim.
lo=lo(:);hi=hi(:);g=g(:);b=b(:);tol=2e-10;
if isempty(A),A=zeros(0,3);b=zeros(0,1);end
assert(isequal(size(H),[3 3])&&numel(g)==3&&all(lo<=hi));
assert(all(isfinite([H(:);g;lo;hi;total;A(:);b])));H=(H+H')/2;
[~,pd]=chol(H);assert(pd==0,'bweek2:H','H must be positive definite.');
assert(total>=sum(lo)-1e-9&&total<=sum(hi)+1e-9,'bweek2:base','Base sum infeasible.');
N=[1 0;0 1;-1 -1];u0=[0;0;total];Hr=N'*H*N;gr=N'*(H*u0+g);
Af=[eye(3);-eye(3);A];bf=[hi;-lo;b];Ar=Af*N;br=bf-Af*u0;
z=-Hr\gr;
if all(Ar*z<=br+tol)
 u=u0+N*z;info=finish(u,H,g,lo,hi,total,A,b,'optimal_interior',0);return
end
poly=[lo(1) lo(2);hi(1) lo(2);hi(1) hi(2);lo(1) hi(2)];
poly=dedup(poly,tol);
for k=1:size(Ar,1)
 a=Ar(k,:)';bb=br(k);
 if norm(a,inf)<1e-14
  if bb<-tol,poly=[];break;else,continue;end
 end
 distance=poly*a-bb;inside=distance<=tol;
 if all(inside),continue;end
 if ~any(inside),poly=[];break;end
 next=zeros(0,2);n=size(poly,1);
 for ii=1:n
  jj=mod(ii,n)+1;pa=poly(ii,:);pb=poly(jj,:);
  if inside(ii)&&inside(jj),next(end+1,:)=pb; %#ok<AGROW>
  elseif inside(ii)~=inside(jj)
   alpha=distance(ii)/(distance(ii)-distance(jj));alpha=max(0,min(1,alpha));
   cross=pa+alpha*(pb-pa);next(end+1,:)=cross; %#ok<AGROW>
   if inside(jj),next(end+1,:)=pb;end %#ok<AGROW>
  end
 end
 poly=dedup(next,tol);
 if isempty(poly),break;end
end
if isempty(poly)
 u=[];info=struct('status','infeasible_polytope','objective',NaN,'feasible',false,...
  'sum_residual',NaN,'bound_violation',NaN,'output_violation',NaN,'vertices',0);return
end
n=size(poly,1);
if n==1,z=poly(1,:)';
else
 dest=poly([2:n 1],:);delta=dest-poly;
 den=sum((delta*Hr).*delta,2);num=sum(delta.*(poly*Hr+gr'),2);
 t=zeros(n,1);ok=den>1e-24;t(ok)=max(0,min(1,-num(ok)./den(ok)));
 cand=poly+delta.*t;
 value=.5*sum((cand*Hr).*cand,2)+cand*gr;
 [~,best]=min(value);z=cand(best,:)';
end
u=u0+N*z;
info=finish(u,H,g,lo,hi,total,A,b,'optimal_polygon',n);
assert(info.bound_violation<2e-8&&info.output_violation<2e-8&&info.sum_residual<2e-8,...
 'bweek2:residual','Returned solution failed normalized feasibility.');
end
function p=dedup(p,tol)
if isempty(p),return;end
keep=[true;max(abs(diff(p,1,1)),[],2)>tol];p=p(keep,:);
if size(p,1)>1&&norm(p(end,:)-p(1,:),inf)<=tol,p(end,:)=[];end
end
function info=finish(u,H,g,lo,hi,total,A,b,status,n)
info=struct('status',status,'objective',.5*u'*H*u+g'*u,'feasible',true,...
 'sum_residual',abs(sum(u)-total),'bound_violation',max([0;lo-u;u-hi]),...
 'output_violation',max([0;A*u-b]),'vertices',n);
end

