function run_prediction_diagnostics()
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'vendor/source'));addpath(fullfile(root,'matlab'));
out=fullfile(root,'results','prediction_diagnostics_v1');assert(~isfolder(out));mkdir(out);
protocol=jsondecode(fileread(fullfile(root,'config/protocol.json')));h=protocol.nodes_s(:)';
indices=[1 2 3 4 46 47];starts=[.3 1.49 1.56 2.69 2.76 4.29];
errorRows={};feasRows={};snapshots={};checks={};count=0;
for source_index=indices
 r=bweek2.load_trace(fullfile(protocol.source_traces,sprintf('test_s%03d_m5.mat',source_index)));
 P=r.cfg.controller;dt=r.cfg.numerics.Ts;dc=r.cfg.numerics.motion_period;model=bweek2.predictor_nodes(P,h);
 Jeq=P.Jbeta+sum(P.J.*P.N.^2);scale=max(P.N.*P.Kt.*P.Imax);
 for t0=starts
  ix=round(t0/dt)+1;mi=round(t0/dc)+1;di=r.motion(mi);
  y=pitch.measurements(r.measurements(ix,:)',3);tauhat=di.estimated_branch_torque;Mhat=-Jeq*di.disturbance_accel;
  Ucmd=di.U_requested;Mtrue=r.load(ix);tauTrue=r.tau(ix,:);nodeIndex=round(h/dt)+1;
  [at,av,xhat]=bweek2.predict_nodes(y,tauhat,Mhat,P,model);
  pred=add_input(at,model,Ucmd);
  checks{end+1}=check(sprintf('stored_prediction_%03d_%g',source_index,t0),norm(pred(:,end)-di.tau_prediction',inf),1e-6);
  si0=recover_current_state(r,ix,P);
  [u0,~]=local_current(y,r.iq_ref(ix,:),P,si0,r.cfg.plant.Udc,dt);
  expected_u=[r.Ud(ix,:);r.Uq(ix,:)];
  checks{end+1}=check(sprintf('current_integrator_%03d_%g',source_index,t0),...
   max(abs(u0(:)-expected_u(:))),1e-8);
  heldFrozen=held_run(r,ix,Ucmd,si0,h(end),'frozen_true');
  heldScheduled=held_run(r,ix,Ucmd,si0,h(end),'scheduled_true');
  heldNominal=held_run(r,ix,Ucmd,si0,h(end),'nominal_fullstate');
  [atTau,~]=bweek2.predict_nodes(y,tauTrue,Mhat,P,model);
  [atLoad,~]=bweek2.predict_nodes(y,tauhat,Mtrue,P,model);
  [atBoth,~]=bweek2.predict_nodes(y,tauTrue,Mtrue,P,model);
  predTau=add_input(atTau,model,Ucmd);predLoad=add_input(atLoad,model,Ucmd);predBoth=add_input(atBoth,model,Ucmd);
  x=r.x(ix,:)';yn=pitch.measurements(x,3);
  Uact=P.N.*1.5*P.p.*(P.psi.*yn.iq+(P.Ld-P.Lq).*yn.id.*yn.iq);
  xn=[(yn.theta./P.N)';yn.beta;(yn.omega./P.N)';yn.beta_dot;Uact'];
  Uapplied=max(min(Ucmd./(P.N.*P.Kt),r.capacity_true(ix,:)),-r.capacity_true(ix,:)).*(P.N.*P.Kt);
  predNom=zeros(3,numel(h));
  for j=1:numel(h)
   predNom(:,j)=model.Ct*(model.Phi(:,:,j)*xn+model.Gamma(:,:,j)*Uapplied'+model.GammaLoad(:,:,j)*Mtrue);
  end
  actualFrozen=heldFrozen.tau(nodeIndex,:)';actualScheduled=heldScheduled.tau(nodeIndex,:)';actualNom=heldNominal.tau(nodeIndex,:)';
  futureActual=r.tau(ix+round(h/dt),:)';
  names={'deployable_vs_frozen_hold','tau_oracle_only','load_oracle_only','tau_and_load_oracle',...
   'nominal_fullstate_model_reduction','future_external_change','future_replanning'};
  errors={actualFrozen-pred,actualFrozen-predTau,actualFrozen-predLoad,actualFrozen-predBoth,...
   actualNom-predNom,actualScheduled-actualFrozen,futureActual-actualScheduled};
  crosses=any(r.load(ix:ix+round(h(end)/dt))~=r.load(ix))||any(any(r.capacity_true(ix:ix+round(h(end)/dt),:)~=r.capacity_true(ix,:)));
  for mode=1:numel(names)
   for j=1:numel(h)
    e=errors{mode}(:,j);
    errorRows{end+1}=struct('source_index',source_index,'case_id',r.cfg.scenario.name,...
     'scenario_class',r.cfg.sample.class,'snapshot_time_s',t0,'node_s',h(j),'diagnostic',names{mode},...
     'rms_branch_error_Nm',sqrt(mean(e.^2)),'max_abs_branch_error_Nm',max(abs(e)),...
     'error_1_Nm',e(1),'error_2_Nm',e(2),'error_3_Nm',e(3),'crosses_external_change',crosses);
   end
  end
  previous=r.motion(mi-1).U_requested;
  cap=coord.capacity_bounds(r.capacity_reported(ix,:),r.capacity_reported(ix,:),P);
  f=coord.feasible_set(di.request,previous,cap,P.slew,dc);
  for L=protocol.limits_Nm(:)'
   [A,b]=bweek2.assemble_output_constraints(at,model,L,scale,0);
   fi=bweek2.check_output_feasibility(f.lower/scale,f.upper/scale,f.total/scale,A,b,scale,true);
   feasRows{end+1}=struct('source_index',source_index,'case_id',r.cfg.scenario.name,...
    'snapshot_time_s',t0,'limit_Nm',L,'feasible',fi.feasible,...
    'minimum_uniform_nominal_slack_Nm',fi.minimum_uniform_slack_Nm,...
    'requested_total_Nm',di.request,'feasible_total_Nm',f.total,...
    'current_estimated_excess_Nm',max([0;abs(tauhat(:))-L]),...
    'phase1_status',fi.slack_reference_status);
  end
  count=count+1;
  snapshots{end+1}=struct('source_index',source_index,'time_s',t0,'x14',x,'xhat11',xhat,...
   'si0',si0,'Ucmd',Ucmd,'Mhat',Mhat,'Mtrue_offline_only',Mtrue,...
   'held_frozen',heldFrozen,'held_scheduled',heldScheduled,'nominal_fullstate',heldNominal,...
   'predictions',pred);
 end
 fprintf('PREDICTION_SOURCE %03d snapshots=%d\n',source_index,count);
end
err=struct2table([errorRows{:}]);feas=struct2table([feasRows{:}]);chk=struct2table([checks{:}]);
writetable(err,fullfile(out,'prediction_error_channels.csv'));
writetable(feas,fullfile(out,'snapshot_feasibility.csv'));writetable(chk,fullfile(out,'checks.csv'));
save(fullfile(out,'counterfactual_snapshots.mat'),'snapshots','protocol','-v7');
report=struct('snapshots',count,'counterfactual_windows',3*count,'error_rows',height(err),...
 'feasibility_rows',height(feas),'checks',height(chk),'checks_passed',all(chk.passed),...
 'scope','Selected observed development states. Oracle quantities used only in offline diagnostic arms. Error channels are matched contrasts, not additive variance attribution or deterministic bounds.');
bweek2.write_json(fullfile(out,'report.json'),report);disp(report);
assert(report.checks_passed,'bweek2:diagnostics','Read checks.csv, failures retained.');
end
function pred=add_input(at,model,U)
pred=at;for j=1:model.node_count,pred(:,j)=pred(:,j)+model.Btau(:,:,j)*U(:);end
end
function si=recover_current_state(r,ix,P)
y=pitch.measurements(r.measurements(ix,:)',3);err=[-y.id;r.iq_ref(ix,:)-y.iq];we=P.p*y.omega;
ff=[-we.*P.Lq.*y.iq;we.*(P.Ld.*y.id+P.psi)];
raw=[r.ud_cmd(ix,:);r.uq_cmd(ix,:)];
si=struct('integral',raw-[P.Kp_i;P.Kp_i].*err-ff-r.cfg.numerics.Ts*[P.Ki_i;P.Ki_i].*err);
end
function [u,si]=local_current(y,iq,P,si,Udc,dt)
[u,si]=pitch.current_controller(y,iq,P,si,dt);
if Udc~=P.Udc
 before=u;factor=min(1,(Udc/sqrt(3))./max(hypot(u(1,:),u(2,:)),eps));u=u.*factor;
 si.integral=si.integral+dt*P.Kaw_i*(u-before);
end
end
function out=held_run(r,ix,U,si,H,mode)
dt=r.cfg.numerics.Ts;steps=round(H/dt);P=r.cfg.controller;x=r.x(ix,:)';
tau=zeros(steps+1,3);X=zeros(steps+1,14);
p0=r.cfg.plant;M0=r.load(ix);ct0=r.capacity_true(ix,:);
if strcmp(mode,'nominal_fullstate')
 fields=fieldnames(p0);for k=1:numel(fields),if isfield(P,fields{k}),p0.(fields{k})=P.(fields{k});end;end
end
for k=0:steps
 t=r.t(ix+k);p=p0;M=M0;ct=ct0;
 if strcmp(mode,'scheduled_true'),[p,M,ct]=pitch.scenario_at(t,r.cfg);end
 X(k+1,:)=x';[~,d]=pitch.plant_rhs(t,x,zeros(2,3),p,M);tau(k+1,:)=d.tau;
 if k==steps,break;end
 noise=r.measurements(ix+k,:)-r.x(ix+k,:);
 if strcmp(mode,'nominal_fullstate'),noise=zeros(1,14);end
 y=pitch.measurements(x+noise',3);
 iq=max(min(U./(P.N.*P.Kt),ct),-ct);
 [u,si]=local_current(y,iq,P,si,p.Udc,dt);
 k1=pitch.plant_rhs(t,x,u,p,M);k2=pitch.plant_rhs(t+dt/2,x+dt*k1/2,u,p,M);
 k3=pitch.plant_rhs(t+dt/2,x+dt*k2/2,u,p,M);k4=pitch.plant_rhs(t+dt,x+dt*k3,u,p,M);
 x=x+dt/6*(k1+2*k2+2*k3+k4);
end
out=struct('mode',mode,'relative_time',(0:steps)'*dt,'tau',tau,'x',X);
end
function s=check(name,error,tolerance)
s=struct('name',name,'error',error,'tolerance',tolerance,'passed',isfinite(error)&&error<=tolerance);
end

