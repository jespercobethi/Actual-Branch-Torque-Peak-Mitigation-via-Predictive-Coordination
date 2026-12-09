function model=predictor_nodes(P,h)
% Fixed nominal information only; node times are relative to current sample.
h=h(:)';assert(all(isfinite(h))&&all(h>0)&&all(diff(h)>0));
base=coord.predictor(P);m=numel(h);
model=base;model.legacy=base;model.h=h;model.node_count=m;
model.Phi=zeros(11,11,m);model.Gamma=zeros(11,3,m);model.GammaLoad=zeros(11,1,m);
model.Btau=zeros(3,3,m);model.Bvel=zeros(3,3,m);
aug=[base.A base.B base.E;zeros(4,15)];
for j=1:m
 F=expm(aug*h(j));
 model.Phi(:,:,j)=F(1:11,1:11);model.Gamma(:,:,j)=F(1:11,12:14);
 model.GammaLoad(:,:,j)=F(1:11,15);
 model.Btau(:,:,j)=base.Ct*model.Gamma(:,:,j);model.Bvel(:,:,j)=base.Cv*model.Gamma(:,:,j);
end
end

