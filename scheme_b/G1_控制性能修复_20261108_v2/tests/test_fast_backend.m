function test_fast_backend(root,protocolfile,variant)
if nargin<2,protocolfile='protocol_blade_support.json';end
if nargin<3,variant='blade_3';end
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config',protocolfile)));o=g1e.options(p);
file=fullfile(root,'results/blade_support_pilot/D003__blade_3.mat');z=load(file,'r');r=z.r;P=r.cfg.controller;
old=bweek2.predictor_nodes(P,p.nodes_s);new=g1fast.prepare_nodes(P,p.nodes_s);
max_prediction=0;max_allocation=0;max_iq=0;sa=[];sb=[];
for k=1:6000
 ix=1+(k-1)*10;y=pitch.measurements(r.measurements(ix,:)',3);ref=pitch.reference(r.t(ix),r.cfg.scenario);report=r.capacity_reported(ix,:);
 reference_variant=variant;if strcmp(variant,'blade_r010'),reference_variant='blade_3';end
 [ia,sa,da]=g1e.controller_step(y,ref,report,P,sa,.001,reference_variant,p.nodes_s,o);
 [ib,sb,db]=g1fast.controller_step(y,ref,report,P,sb,.001,variant,p.nodes_s,o);
 max_iq=max(max_iq,max(abs(ia-ib)));
 max_prediction=max(max_prediction,max(abs(da.b_node_predictions-db.b_node_predictions),[],'all'));
 max_allocation=max(max_allocation,max(abs(da.U_requested-db.U_requested)));
 assert(max_iq<1e-7&&max_prediction<1e-4&&max_allocation<1e-4,'g1fast:equivalence','Native controller deviates from frozen prototype');
end
report=struct('status','PASS_SEQUENTIAL_INPUT_REPLAY_EQUIVALENCE','updates',6000,'iq_difference_max_A',max_iq,...
 'command_difference_max_Nm',max_allocation,'node_prediction_difference_max_Nm',max_prediction,...
 'plant_or_gain_change',false,'scope','Same measured input sequence, separately evolved controller states; this is not another physical task sample');
bweek2.write_json(fullfile(root,'evidence/fast_backend_equivalence.json'),report);disp(report);
end
