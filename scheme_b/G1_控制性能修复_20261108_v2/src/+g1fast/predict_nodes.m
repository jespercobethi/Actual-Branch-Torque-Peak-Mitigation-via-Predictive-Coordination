function [at,av,x0]=predict_nodes(y,tauhat,Mhat,P,model)
% Same nominal propagation, with fixed output/motion matrices pre-multiplied.
v=y.omega./P.N;
q=y.beta+(tauhat-P.c.*(v-y.beta_dot))./P.k;
Ua=P.N.*1.5*P.p.*(P.psi.*y.iq+(P.Ld-P.Lq).*y.id.*y.iq);
x0=[q';y.beta;v';y.beta_dot;Ua'];
at=reshape(model.free_tau*x0+model.load_tau*Mhat,3,model.node_count);
av=reshape(model.free_velocity*x0+model.load_velocity*Mhat,3,model.node_count);
end
