function result=local_linearization_selected(P)
% Finite-difference map of entire sampled nominal closed loop at static load.
cfg=coord.case_config('C01');cfg.controller=P;p=cfg.plant;M=18000;beta=3*pi/180;T=.001;h=.0001;
y=struct('theta',p.N.*(beta+M/3./p.k),'omega',zeros(1,3),'id',zeros(1,3),...
    'iq',M/3./(p.N.*P.Kt),'beta',beta,'beta_dot',0);
ref=struct('beta',beta,'speed',0);[~,s]=pitch.controller_step(y,ref,[80 80 80],P,[],T);
s.observer=struct('p',zeros(1,3),'f',ones(1,3)*M/3,'tau',ones(1,3)*M/3);
s.z1=0;s.z2=-M/(p.Jbeta+sum(p.J.*p.N.^2));s.previous=ones(3,1)*M/3;s.authority=1;s.beta_g=beta;s.vg=0;
z=[y.theta;y.omega;y.id;y.iq];x=[z(:);beta;0];si.integral=[zeros(1,3);p.Rs.*y.iq];
w0=pack(x,s,si);sc=ones(size(w0));sc(13:14)=.01;sc(15:23)=1e4;sc(26:28)=1e4;sc(30:31)=.01;
epsilons=[1e-5 3e-6 1e-6];radius=zeros(size(epsilons));jac=cell(size(epsilons));eigvals=jac;
for k=1:numel(epsilons)
    J=zeros(numel(w0));
    for i=1:numel(w0)
        de=zeros(size(w0));de(i)=epsilons(k)*sc(i);
        J(:,i)=(map(w0+de)-map(w0-de))/(2*de(i));
    end
    jac{k}=J;eigvals{k}=eig(J);radius(k)=max(abs(eigvals{k}));
end
result=struct('equilibrium',w0,'residual',norm(map(w0)-w0,Inf),'epsilons',epsilons,...
    'spectral_radius',radius,'jacobians',{jac},'eigenvalues',{eigvals},'cfg',cfg,...
    'scope','one nominal unsaturated equilibrium, sampled map; not global stability');
    function next=map(w)
        xx=w(1:14);ss=s;ss.observer.p=w(15:17)';ss.observer.f=w(18:20)';ss.observer.tau=w(21:23)';
        ss.z1=w(24);ss.z2=w(25);ss.previous=w(26:28);ss.authority=w(29);ss.beta_g=w(30);ss.vg=w(31);
        ii.integral=reshape(w(32:37),2,3);
        yy=pitch.measurements(xx,3);[iq,ss]=pitch.controller_step(yy,ref,[80 80 80],P,ss,T);
        for jj=1:10
            yy=pitch.measurements(xx,3);[u,ii]=pitch.current_controller(yy,iq,P,ii,h);
            a=pitch.plant_rhs(0,xx,u,p,M);b=pitch.plant_rhs(0,xx+h*a/2,u,p,M);
            c=pitch.plant_rhs(0,xx+h*b/2,u,p,M);d=pitch.plant_rhs(0,xx+h*c,u,p,M);
            xx=xx+h*(a+2*b+2*c+d)/6;
        end
        next=pack(xx,ss,ii);
    end
end
function w=pack(x,s,si)
w=[x;s.observer.p';s.observer.f';s.observer.tau';s.z1;s.z2;s.previous;s.authority;s.beta_g;s.vg;si.integral(:)];
end
