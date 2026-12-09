function check_monitor(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));cd(root);
old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');z=load(fullfile(old,'results/validation/V039__blade_handoff.mat'),'r');r=z.r;P=r.cfg.controller;
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));o=g1switch.options(p);o.monitor_weight=m.weight;
cache=g1switch.make_cache(P,p.nodes_s,o,'blade_handoff');nodes=bweek2.predictor_nodes(P,p.nodes_s);s=zeros(0,1);ms=zeros(0,1);lp=[];miq=0;mpred=0;actor_pred=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';y=pitch.measurements(frame,3);ref=pitch.reference(r.t(ix),r.cfg.scenario);
 [iq,s,packet,ms,pred,delta]=gmon.step_frame(frame,[ref.beta;ref.speed],r.capacity_reported(ix,:),cache,s,ms,m.weight); %#ok<ASGLU>
 d=r.motion(k);elastic=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
 if isempty(lp),lp=elastic;else,a=exp(-P.observer_bandwidth*.001);lp=a*lp+(1-a)*elastic;end
 fused=d.estimated_branch_torque+m.weight*(elastic-lp);
 [at,~]=bweek2.predict_nodes(y,fused,d.g1_predictor_load_Nm,P,nodes);reference=at;
 for j=1:5,reference(:,j)=at(:,j)+nodes.Btau(:,:,j)*d.U_requested';end
 miq=max(miq,max(abs(iq-r.iq_ref_requested(ix,:))));mpred=max(mpred,max(abs(pred-reference),[],'all'));
 actor_pred=max(actor_pred,max(abs(reshape(packet(cache.diag.PREDICTIONS),3,5)-d.b_node_predictions),[],'all'));
 assert(miq<1e-6&&mpred<1e-4&&actor_pred<1e-4);
end
fresh=gmon.simulate(r.cfg,'blade_handoff',p.nodes_s,o);fields={'t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power'};
for k=1:numel(fields),assert(isequaln(fresh.(fields{k}),r.(fields{k})),'gmon:physical','Monitor changed frozen physical field%s',fields{k});end
out=fullfile(root,'results/monitor_regression');assert(~isfolder(out));mkdir(out);row=bweek4.evaluate(fresh,'blade_handoff',o);r=fresh;save(fullfile(out,'V039__blade_handoff.mat'),'r','row','-v7');
bweek2.write_json(fullfile(out,'V039__blade_handoff.DONE.json'),struct('sha256',bweek4.sha256_file(fullfile(out,'V039__blade_handoff.mat'))));
bweek2.write_json(fullfile(root,'evidence/monitor_equivalence.json'),struct('status','PASS_CAUSAL_MONITOR_REFERENCE_AND_UNCHANGED_ACTOR','updates',6000,'maximum_actor_reference_difference_A',miq,'maximum_monitor_prediction_difference_Nm',mpred,'maximum_actor_prediction_difference_Nm',actor_pred,'exact_physical_arrays',numel(fields),'weight',m.weight));
end
