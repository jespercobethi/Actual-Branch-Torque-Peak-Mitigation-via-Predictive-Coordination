function c=make_cache(P,h,o,variant)
c=gmonnoclr.make_cache(P,h,o,variant);n=bweek2.predictor_nodes(P,h);F=zeros(5,11);B=zeros(5,3);E=zeros(5,1);
for j=1:5,F(j,:)=n.Phi(8,:,j);B(j,:)=n.Gamma(8,:,j);E(j)=n.GammaLoad(8,1,j);end
assert(all(B(5,:)>0));c.beta_model=[F(:);E(:);B(:)];c.guard_gain=o.guard_gain;
end
