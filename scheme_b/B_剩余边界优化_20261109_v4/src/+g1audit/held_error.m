function [rows,windows,checks]=held_error(r,h)
% OFFLINE ONLY: evaluate a held command under scheduled true external inputs.
P=r.cfg.controller;dt=r.cfg.numerics.Ts;dc=r.cfg.numerics.motion_period;
model=bweek2.predictor_nodes(P,h);J=P.Jbeta+sum(P.J.*P.N.^2);
events=unique([r.cfg.scenario.load_schedule(:,1);r.cfg.scenario.capacity_schedule(:,1)]);
starts=.25:.25:5.75;
for event=events(:)',starts=[starts event+[-.01 0 .025 .05 .075 .10]];end
starts=unique(round(max(0,min(r.t(end)-max(h),starts))/dc)*dc);
rows={};windows={};checks={};ni=round(h/dt)+1;
for t0=starts
 ix=round(t0/dt)+1;mi=round(t0/dc)+1;di=r.motion(mi);
 y=pitch.measurements(r.measurements(ix,:)',3);
 Mhat=-J*di.disturbance_accel;
 if ~strcmp(r.b_variant,'window_cost')
  blend=di.g1_compensation_blend;
  Mhat=(1-blend)*Mhat+blend*di.g1_blade_load_est_Nm;
  assert(abs(Mhat-di.g1_predictor_load_Nm)<1e-4,'g1audit:load','Stored load predictor differs from declared observer mixture');
 end
 [at,~]=bweek2.predict_nodes(y,di.estimated_branch_torque,Mhat,P,model);
 independent=at;for j=1:numel(h),independent(:,j)=independent(:,j)+model.Btau(:,:,j)*di.U_requested';end
 pred=di.b_node_predictions;
 assert(max(abs(pred-independent),[],'all')<1e-4,'g1audit:predictor','Stored executed predictor differs from its declared nominal/support model');
 err=[-y.id;r.iq_ref(ix,:)-y.iq];we=P.p*y.omega;
 ff=[-we.*P.Lq.*y.iq;we.*(P.Ld.*y.id+P.psi)];
 raw=[r.ud_cmd(ix,:);r.uq_cmd(ix,:)];
 si=struct('integral',raw-[P.Kp_i;P.Kp_i].*err-ff-dt*[P.Ki_i;P.Ki_i].*err);
 [u0,~]=local_current(y,r.iq_ref(ix,:),P,si,r.cfg.plant.Udc,dt);
 expected=[r.Ud(ix,:);r.Uq(ix,:)];checkerr=max(abs(u0(:)-expected(:)));
 checks{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'current_reconstruction_error_V',checkerr,'passed',checkerr<1e-8);
 steps=round(max(h)/dt);tau=zeros(steps+1,3);x=r.x(ix,:)';U=di.U_requested;
 for k=0:steps
  t=r.t(ix+k);[p,M,ct]=pitch.scenario_at(t,r.cfg);
  [~,pd]=pitch.plant_rhs(t,x,zeros(2,3),p,M);tau(k+1,:)=pd.tau;
  if k==steps,break;end
  noise=r.measurements(ix+k,:)-r.x(ix+k,:);y=pitch.measurements(x+noise',3);
  iq=max(min(U./(P.N.*P.Kt),ct),-ct);[u,si]=local_current(y,iq,P,si,p.Udc,dt);
  sub=r.cfg.numerics.substeps;dh=dt/sub;
  for m=1:sub
   tk=t+(m-1)*dh;k1=pitch.plant_rhs(tk,x,u,p,M);k2=pitch.plant_rhs(tk+dh/2,x+dh*k1/2,u,p,M);
   k3=pitch.plant_rhs(tk+dh/2,x+dh*k2/2,u,p,M);k4=pitch.plant_rhs(tk+dh,x+dh*k3,u,p,M);
   x=x+dh/6*(k1+2*k2+2*k3+k4);
  end
 end
 actual=tau(ni,:)';e=actual-pred;
 windows{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'held_U_Nm',U,'predictions_Nm',pred,'actual_tau_Nm',actual,'held_tau_Nm',tau);
 for j=1:numel(h)
  rows{end+1}=struct('case_id',r.cfg.b_case_id,'split',r.cfg.w3_split,'start_s',t0,'node_s',h(j),...
   'error_1_Nm',e(1,j),'error_2_Nm',e(2,j),'error_3_Nm',e(3,j),'max_abs_error_Nm',max(abs(e(:,j))));
 end
end
end
function [u,si]=local_current(y,iq,P,si,Udc,dt)
[u,si]=pitch.current_controller(y,iq,P,si,dt);
if Udc~=P.Udc
 before=u;factor=min(1,(Udc/sqrt(3))./max(hypot(u(1,:),u(2,:)),eps));u=u.*factor;
 si.integral=si.integral+dt*P.Kaw_i*(u-before);
end
end
