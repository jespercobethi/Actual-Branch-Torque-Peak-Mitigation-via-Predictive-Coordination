function [at,av,x0]=predict_state(y,tauhat,Mhat,P,model)
v=y.omega./P.N;
% Reconstruct nominal elastic state consistent with observed branch load.
q=y.beta+(tauhat-P.c.*(v-y.beta_dot))./P.k;
Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);
x0=[q';y.beta;v';y.beta_dot;Ua'];
free=model.Ad*x0+model.Ed*Mhat;
at=model.Ct*free; av=model.Cv*free;
end
