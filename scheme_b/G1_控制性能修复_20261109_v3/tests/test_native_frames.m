function test_native_frames(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/protocol_blade_support.json')));o=g1e.options(p);
z=load(fullfile(root,'results/blade_support_pilot/D003__blade_5.mat'),'r');r=z.r;P=r.cfg.controller;
cache=g1native.make_cache(P,p.nodes_s,o,'blade_5');state=zeros(0,1);s=[];maximum=0;diagmax=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';y=pitch.measurements(frame,3);ref=pitch.reference(r.t(ix),r.cfg.scenario);
 [a,s,da]=g1e.controller_step(y,ref,r.capacity_reported(ix,:),P,s,.001,'blade_5',p.nodes_s,o);
 [b,state,packet]=g1native.step_frame(frame,[ref.beta;ref.speed],r.capacity_reported(ix,:),cache,state);
 db=g1native.format_diag(packet,cache,'blade_5');maximum=max(maximum,max(abs(a-b)));
 diagmax=max(diagmax,max(abs(da.b_node_predictions-db.b_node_predictions),[],'all'));
 assert(maximum<1e-6&&diagmax<1e-3,'g1native:frameEquivalence','Raw-frame controller differs');
end
si=[];integral=zeros(2,3);max_voltage=0;
for k=1:10000
 frame=r.measurements(k,:)';y=pitch.measurements(frame,3);
 [a,si,ci]=pitch.current_controller(y,r.iq_ref(k,:),P,si,r.cfg.numerics.Ts);
 [b,integral,raw,saturated]=g1_current_mex(frame,r.iq_ref(k,:)',cache.params,integral,r.cfg.numerics.Ts);
 max_voltage=max(max_voltage,max(abs(a-b),[],'all'));
 assert(max_voltage<1e-8&&max(abs(raw-ci.raw),[],'all')<1e-8&&max(abs(integral-si.integral),[],'all')<1e-8&&isequal(logical(saturated),ci.saturated));
end
cfg=coord.case_config('C02');cfg.numerics.Tend=.25;cfg.scenario.reference_start=0;cfg.scenario.reference_duration=.1;
cfg.scenario.load_schedule=[0 5000;.07 12000];cfg.scenario.events=[0 .07 .1];
a=bweek4.simulate(cfg,'window_cost',p.nodes_s,o);b=g1native.simulate(cfg,'window_cost',p.nodes_s,o);
assert(isequaln(a.x,b.x)&&isequaln(a.Ud,b.Ud)&&isequaln(a.Uq,b.Uq));
cfg.plant.Udc=190;
a=g1e.simulate(cfg,'blade_5',p.nodes_s,o);b=g1native.simulate(cfg,'blade_5',p.nodes_s,o);
plantmax=max(abs(a.x-b.x),[],'all');voltagemax=max([max(abs(a.Ud-b.Ud),[],'all'),max(abs(a.Uq-b.Uq),[],'all')]);
assert(plantmax<1e-7&&voltagemax<1e-7,'g1native:physicalEquivalence','Raw-frame simulator/current applied-voltage feedback differs');
report=struct('status','PASS_RAW_FRAME_SEQUENTIAL_EQUIVALENCE','outer_updates',6000,'current_PI_updates',10000,...
 'maximum_current_reference_difference_A',maximum,'maximum_prediction_difference_Nm',diagmax,...
 'maximum_PI_voltage_difference_V',max_voltage,'frozen_baseline_simulator_exact',true,...
 'short_physical_state_difference_max',plantmax,'short_applied_voltage_difference_V',voltagemax,...
 'online_diagnostic_values_computed_before_return',true,'only_logger_text_presentation_offline',true);
bweek2.write_json(fullfile(root,'evidence/native_frame_equivalence.json'),report);disp(report);
end
