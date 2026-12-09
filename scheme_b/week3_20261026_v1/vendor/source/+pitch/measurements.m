function y=measurements(x,n)
% Only observable states; no plant constants or true branch torque.
z=reshape(x(1:4*n),4,n);
y=struct('theta',z(1,:),'omega',z(2,:),'id',z(3,:),'iq',z(4,:),...
    'beta',x(end-1),'beta_dot',x(end));
end
