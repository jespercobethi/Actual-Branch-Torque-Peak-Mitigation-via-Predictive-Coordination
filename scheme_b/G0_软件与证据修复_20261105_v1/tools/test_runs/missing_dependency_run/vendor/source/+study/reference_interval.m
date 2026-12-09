function x=reference_interval(x,u,p,M,dt)
% Independent output-coordinate equations and variable-step integration.
z=reshape(x(1:12),4,3);z(1,:)=z(1,:)./p.N;z(2,:)=z(2,:)./p.N;
xx=[z(:);x(13:14)];
[~,xx]=ode45(@(~,a)study.reference_rhs(a,u,p,M),[0 dt],xx,odeset('RelTol',1e-10,'AbsTol',1e-11));
z=reshape(xx(end,1:12),4,3);z(1,:)=z(1,:).*p.N;z(2,:)=z(2,:).*p.N;
x=[z(:);xx(end,13:14)'];
end
