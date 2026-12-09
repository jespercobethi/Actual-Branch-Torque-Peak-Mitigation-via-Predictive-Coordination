function test_handoff_native(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/protocol_handoff.json')));o=g1switch.options(p);
z=load(fullfile(root,'results/development_reference/C011__window_cost.mat'),'r');r=z.r;P=r.cfg.controller;
cache=g1switch.make_cache(P,p.nodes_s,o,p.selected_variant);state=zeros(0,1);s=[];max_iq=0;max_pred=0;max_blend=0;handoff=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';y=pitch.measurements(frame,3);ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
 [a,s,da]=g1switch.controller_reference(y,ref,reported,P,s,.001,p.selected_variant,p.nodes_s,o);
 [b,state,packet]=g1switch.step_frame(frame,[ref.beta;ref.speed],reported,cache,state);db=g1switch.format_diag(packet,cache,p.selected_variant);
 max_iq=max(max_iq,max(abs(a-b)));max_pred=max(max_pred,max(abs(da.b_node_predictions-db.b_node_predictions),[],'all'));
 max_blend=max(max_blend,abs(da.g1_compensation_blend-db.g1_compensation_blend));handoff=handoff+(db.g1_compensation_blend>db.g1_activation+.001);
 if max_iq>1e-6||max_pred>1e-3||max_blend>1e-8
  save(fullfile(root,'evidence/handoff_native_mismatch.mat'),'k','a','b','da','db','s','state');error('g1switch:equivalence','Observer handoff mismatch at %d',k);
 end
end
assert(handoff>0);si=[];integral=zeros(2,3);max_voltage=0;
for k=1:1000
 frame=r.measurements(k,:)';y=pitch.measurements(frame,3);
 [a,si,ci]=pitch.current_controller(y,r.iq_ref(k,:),P,si,r.cfg.numerics.Ts);
 [b,integral,raw,saturated]=g1_handoff_current_mex(frame,r.iq_ref(k,:)',cache.params,integral,r.cfg.numerics.Ts);
 max_voltage=max(max_voltage,max(abs(a-b),[],'all'));assert(max_voltage<1e-8&&max(abs(raw-ci.raw),[],'all')<1e-8&&isequal(logical(saturated),ci.saturated));
end
bweek2.write_json(fullfile(root,'evidence/handoff_native_equivalence.json'),struct('status','PASS_OBSERVER_HANDOFF_EQUIVALENCE','outer_updates',6000,'handoff_branch_updates',handoff,'current_updates',1000,'maximum_reference_difference_A',max_iq,'maximum_prediction_difference_Nm',max_pred,'maximum_blend_difference',max_blend,'maximum_PI_voltage_difference_V',max_voltage));
end
