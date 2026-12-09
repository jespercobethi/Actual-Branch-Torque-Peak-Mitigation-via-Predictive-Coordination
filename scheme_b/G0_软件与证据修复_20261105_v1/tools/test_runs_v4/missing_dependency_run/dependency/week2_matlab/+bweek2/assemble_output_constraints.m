function [A,b,meta]=assemble_output_constraints(at,model,limit,scale,margin)
% Variable u=U/scale. Output constraints are nominal sample-node inequalities.
if isscalar(limit),limit=repmat(limit,3,1);end
if nargin<5||isempty(margin),margin=zeros(size(at));end
if isscalar(margin),margin=repmat(margin,size(at));end
assert(isequal(size(at),[3 model.node_count])&&all(limit>0)&&all(isfinite(limit)));
assert(isequal(size(margin),size(at))&&all(margin(:)>=0));
m=model.node_count;A=zeros(6*m,3);b=zeros(6*m,1);
for j=1:m
 G=model.Btau(:,:,j);L=limit(:)-margin(:,j);ix=(j-1)*6+(1:6);
 A(ix,:)=[G;-G];b(ix)=[L-at(:,j);L+at(:,j)]/scale;
end
meta=struct('units','u normalized; inequalities divided by scale','nodes_s',model.h,...
 'limit_Nm',limit(:),'margin_Nm',margin,'node_guarantee','nominal held-input nodes only');
end

