function test_full_native(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/protocol_blade_support.json')));o=g1e.options(p);
z=load(fullfile(root,'results/blade_support_pilot/D003__blade_5.mat'),'r');r=z.r;P=r.cfg.controller;
Pn=P;Pn.g1_native_cache=g1native.make_cache(P,p.nodes_s,o,'blade_5');
sa=[];sb=[];max_iq=0;max_command=0;max_pred=0;max_credit=0;
for k=1:6000
 ix=1+(k-1)*10;y=pitch.measurements(r.measurements(ix,:)',3);ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
 [a,sa,da]=g1e.controller_step(y,ref,reported,P,sa,.001,'blade_5',p.nodes_s,o);
 [b,sb,db]=g1native.controller_step(y,ref,reported,Pn,sb,.001,'blade_5',p.nodes_s,o);
 max_iq=max(max_iq,max(abs(a-b)));max_command=max(max_command,max(abs(da.U_requested-db.U_requested)));
 max_pred=max(max_pred,max(abs(da.b_node_predictions-db.b_node_predictions),[],'all'));
 max_credit=max(max_credit,abs(da.g1_credit_Nms-db.g1_credit_Nms));
 if max_iq>=1e-6||max_command>=1e-3||max_pred>=1e-3||max_credit>=1e-3
  save(fullfile(root,'evidence/full_native_mismatch.mat'),'k','sa','sb','da','db','a','b');
  error('g1native:equivalence','Full C controller differs at update %d: current %.6g, command %.6g, prediction %.6g',k,max_iq,max_command,max_pred);
 end
end
sia=[];sib=[];max_voltage=0;max_integral=0;max_raw=0;
for k=1:10000
 y=pitch.measurements(r.measurements(k,:)',3);
 [a,sia,ca]=pitch.current_controller(y,r.iq_ref(k,:),P,sia,r.cfg.numerics.Ts);
 [b,sib,cb]=g1native.current_controller(y,r.iq_ref(k,:),Pn,sib,r.cfg.numerics.Ts);
 max_voltage=max(max_voltage,max(abs(a-b),[],'all'));max_integral=max(max_integral,max(abs(sia.integral-sib.integral),[],'all'));
 max_raw=max(max_raw,max(abs(ca.raw-cb.raw),[],'all'));
 assert(max_voltage<1e-8&&max_integral<1e-8&&max_raw<1e-8&&isequal(ca.saturated,cb.saturated),'g1native:PIEquivalence','Current-loop equation mismatch');
end
report=struct('status','PASS_FULL_NATIVE_SEQUENTIAL_EQUIVALENCE','outer_updates',6000,'current_PI_updates',10000,...
 'maximum_current_reference_difference_A',max_iq,'maximum_command_difference_Nm',max_command,...
 'maximum_prediction_difference_Nm',max_pred,'maximum_credit_difference_Nms',max_credit,...
 'maximum_PI_voltage_difference_V',max_voltage,'maximum_PI_integral_difference_V',max_integral,'maximum_PI_raw_difference_V',max_raw,...
 'same_plant_parameters_and_gains',true,'scope','Separate controller/PI states evolved on identical measured histories; not new independent task samples');
bweek2.write_json(fullfile(root,'evidence/full_native_equivalence.json'),report);disp(report);
end
