function [iq,s,info]=step(method,y,ref,P,s,dt)
% Baselines only: no QP, no capacity redistribution, no plant-true torque.
n=P.n; Jeq=P.Jbeta+sum(P.J.*P.N.^2);
if isempty(s)
    s=struct('integral',0,'balance',zeros(1,n),'master_previous',0,...
        'z1',zeros(1,n),'z2',zeros(1,n),'td',zeros(1,n),...
        'sync_int',zeros(1,n),'de',zeros(1,n),'eprev',zeros(1,n));
end
vref=ref.speed+P.position_gain*(ref.beta-y.beta);
vref=max(min(vref,P.max_pitch_rate),-P.max_pitch_rate);
cap=P.N.*P.Kt.*P.Imax;
if strcmp(method,'legacy_v2_adapted')
    % Historical v2 speed coupling, supplied with common pitch-position reference.
    es=n/(n-1)*(y.omega-mean(y.omega));
    s.de=s.de+dt/.002*((es-s.eprev)/dt-s.de); s.eprev=es;
    s.sync_int=max(min(s.sync_int+8*es*dt,6),-6);
    comp=max(min(.85*es+s.sync_int+.045*s.de,5),-5);
    wref=P.N*vref-comp; s.td=s.td+dt*120*(wref-s.td);
    b0=P.Kt./(P.J+P.Jbeta/n./P.N.^2);
    innovation=y.omega-s.z1;
    s.z1=s.z1+dt*(s.z2+2*P.adrc_wo*innovation+b0.*y.iq);
    s.z2=s.z2+dt*P.adrc_wo^2*innovation;
    raw=(P.adrc_wc*(s.td-s.z1)-s.z2)./b0-.40*es;
    iq=max(min(raw,P.Imax),-P.Imax);
    U=iq.*P.Kt.*P.N; tauhat=nan(1,n);
else
    velocity=y.beta_dot;
    if strcmp(method,'master_torque_pi'), velocity=y.omega(1)/P.N(1); end
    err=vref-velocity;
    total_raw=Jeq*P.wc*err+s.integral;
    total=max(min(total_raw,sum(cap)),-sum(cap));
    s.integral=s.integral+dt*(Jeq*(P.wc/2)^2*err+P.wc*(total-total_raw));
    U=ones(1,n)*total/n;
    tauhat=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
    if strcmp(method,'master_torque_pi')
        U(2:end)=s.master_previous; s.master_previous=U(1);
    else
        e=tauhat-mean(tauhat);
        s.balance=s.balance+dt*P.balance_ki*e;
        s.balance=s.balance-mean(s.balance);
        correction=P.balance_kp*e+s.balance;
        correction=max(min(correction,.3*min(cap)),-.3*min(cap));
        correction=correction-mean(correction); U=U-correction;
    end
    U=max(min(U,cap),-cap); iq=U./(P.N.*P.Kt);
end
info=struct('U_requested',U,'estimated_branch_torque',tauhat,'vref',vref);
end
