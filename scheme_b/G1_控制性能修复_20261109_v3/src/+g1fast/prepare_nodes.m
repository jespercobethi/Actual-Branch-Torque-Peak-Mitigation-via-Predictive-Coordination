function nodes=prepare_nodes(P,h)
nodes=bweek2.predictor_nodes(P,h);m=numel(h);
nodes.free_tau=zeros(3*m,11);nodes.free_velocity=nodes.free_tau;
nodes.load_tau=zeros(3*m,1);nodes.load_velocity=nodes.load_tau;
for j=1:m
 ix=3*j-2:3*j;
 nodes.free_tau(ix,:)=nodes.Ct*nodes.Phi(:,:,j);nodes.free_velocity(ix,:)=nodes.Cv*nodes.Phi(:,:,j);
 nodes.load_tau(ix)=nodes.Ct*nodes.GammaLoad(:,:,j);nodes.load_velocity(ix)=nodes.Cv*nodes.GammaLoad(:,:,j);
end
end
