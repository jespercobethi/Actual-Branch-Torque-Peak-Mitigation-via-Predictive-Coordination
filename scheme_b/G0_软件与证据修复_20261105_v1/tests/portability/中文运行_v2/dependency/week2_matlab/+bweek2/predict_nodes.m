function [at,av,x0]=predict_nodes(y,tauhat,Mhat,P,model)
[~,~,x0]=coord.predict_state(y,tauhat,Mhat,P,model.legacy);
m=model.node_count;at=zeros(3,m);av=at;
for j=1:m
 free=model.Phi(:,:,j)*x0+model.GammaLoad(:,:,j)*Mhat;
 at(:,j)=model.Ct*free;av(:,j)=model.Cv*free;
end
end

