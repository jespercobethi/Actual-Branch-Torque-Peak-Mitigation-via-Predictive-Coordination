function [H,g]=window_objective(f,previous,P,at,av,model,scale)
D=eye(3)-f.rho*ones(1,3);V=eye(3)-ones(3)/3;
ws=P.share_weight;wd=P.move_weight*P.use_movement;
H=(ws+wd)*eye(3);g=-ws*f.rho*f.total/scale-wd*previous(:)/scale;
weight=1/model.node_count;
for j=1:model.node_count
 T=D*model.Btau(:,:,j);a=D*at(:,j)/scale;
 Q=V*model.Bvel(:,:,j)*scale/P.velocity_scale;b=V*av(:,j)/P.velocity_scale;
 H=H+weight*(P.torque_weight*(T'*T)+P.velocity_weight*(Q'*Q));
 g=g+weight*(P.torque_weight*T'*a+P.velocity_weight*Q'*b);
end
H=(H+H')/2;
end

