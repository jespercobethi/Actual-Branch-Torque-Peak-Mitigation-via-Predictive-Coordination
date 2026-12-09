function dx=reference_rhs(x,u,p,M)
% Independent state definition [output q,v,id,iq] for each drive; beta,nu.
dx=zeros(14,1);torque=zeros(3,1);
for i=1:3
    j=4*(i-1);q=x(j+1);v=x(j+2);id=x(j+3);iq=x(j+4);
    torque(i)=p.k(i)*(q-x(13))+p.c(i)*(v-x(14));
    em=1.5*p.p*(p.psi(i)+(p.Ld(i)-p.Lq(i))*id)*iq;
    dx(j+1)=v;
    dx(j+2)=(p.N(i)*em-torque(i)-p.b(i)*p.N(i)^2*v)/(p.J(i)*p.N(i)^2);
    dx(j+3)=(u(1,i)-p.Rs(i)*id+p.p*p.N(i)*v*p.Lq(i)*iq)/p.Ld(i);
    dx(j+4)=(u(2,i)-p.Rs(i)*iq-p.p*p.N(i)*v*(p.Ld(i)*id+p.psi(i)))/p.Lq(i);
end
dx(13)=x(14);dx(14)=(sum(torque)-M-p.bbeta*x(14))/p.Jbeta;
end
