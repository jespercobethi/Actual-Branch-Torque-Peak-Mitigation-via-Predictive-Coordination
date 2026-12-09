root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin/msvc3'));cd(root);
q=load(fullfile(root,'results/monitor_regression/V039__blade_handoff.mat'),'r');r=q.r;P=r.cfg.controller;p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);cache=gmonnoclr.make_cache(P,p.nodes_s,o,'blade_handoff');
s=zeros(0,1);ms=zeros(0,1);integral=zeros(2,3);miq=0;mp=0;mm=0;mu=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);
 [iq,s,z]=frozen_msvc_actor(frame(cache.sensor_order),[ref.beta;ref.speed],double(r.capacity_reported(ix,:)'),cache.params,cache.model,s);
 [pred,ms]=local_monitor(frame,z,cache,ms);
 miq=max(miq,max(abs(iq-r.iq_ref_requested(ix,:))));mp=max(mp,max(abs(reshape(z(cache.diag.PREDICTIONS),3,5)-r.motion(k).b_node_predictions),[],'all'));
 mm=max(mm,max(abs(pred-r.motion(k).g4_monitor_predictions),[],'all'));
 for j=0:9
  index=ix+j;applied=max(min(iq,r.capacity_true(index,:)),-r.capacity_true(index,:));
  [u,integral]=local_current(r.measurements(index,:)',applied,cache.params,integral,r.cfg.numerics.Ts,r.cfg.plant.Udc,P.Udc,P.Kaw_i);
  mu=max(mu,max(abs(u-[r.Ud(index,:);r.Uq(index,:)]),[],'all'));
 end
 assert(miq<1e-6&&mp<1e-4&&mm<1e-4&&mu<1e-7,'versioned:equivalence','Versioned MEX changed mathematics');
end
bweek2.write_json(fullfile(root,'evidence/msvc_mex_equivalence.json'),struct('status','NUMERIC_EQUIVALENCE_PASSED_PENDING_ACTUAL_EXIT','outer_updates',6000,'current_updates',60000,'maximum_iq_A',miq,'maximum_actor_prediction_Nm',mp,'maximum_monitor_prediction_Nm',mm,'maximum_physical_voltage_V',mu,'compiler_root_cause_proven',false));
function [p,ms]=local_monitor(frame,z,cache,ms)
[p,ms,~]=frozen_msvc_monitor(frame,z(cache.diag.TAUHAT),z(cache.diag.PREDICTOR_LOAD),z(cache.diag.U),cache.params,cache.model,ms,1);
end
function [u,xi]=local_current(frame,iq,p,xi,dt,bus,nominalbus,kaw)
[u,xi,~,~]=frozen_msvc_current(frame,double(iq(:)),p,xi,dt);
if bus~=nominalbus
 before=u;factor=min(1,(bus/sqrt(3))./max(hypot(u(1,:),u(2,:)),eps));u=u.*factor;xi=xi+dt*kaw*(u-before);
end
end
