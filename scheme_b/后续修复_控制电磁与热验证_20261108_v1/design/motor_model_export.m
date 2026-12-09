function [cfg,info]=motor_model_export(file,template,mode)
% Grouped SI parameter mapping. Unaccepted FE models fail closed by default.
if nargin<3,mode='accepted_only';end
m=jsondecode(fileread(file));assert(isfield(m,'design_id')&&~isempty(m.design_id));
accepted=isfield(m,'eligible_for_controller_parameter_replacement')&&m.eligible_for_controller_parameter_replacement;
assert(accepted||strcmp(mode,'explicit_conditional_exploration'),'repair:unacceptedDesign',...
 'This field model has not passed the parameter-export gate; explicit conditional exploration only.');
source={'Rs_phase_20C_ohm','Ld_H','Lq_H','psi_Wb','rotor_inertia_kg_m2'};
target={'Rs','Ld','Lq','psi','J'};values=zeros(1,5);
for k=1:5
 assert(isfield(m,source{k})&&isscalar(m.(source{k}))&&isfinite(m.(source{k}))&&m.(source{k})>0,...
  'repair:incompleteDesign','Missing grouped motor field: %s',source{k});values(k)=m.(source{k});
end
cfg=template;
for k=1:5,cfg.plant.(target{k})=values(k)*ones(1,3);cfg.controller.(target{k})=values(k)*ones(1,3);end
P=cfg.controller;P.Kt=1.5*P.p*P.psi;
% Preserve the declared current-loop bandwidth, rebuild its motor-dependent gains.
P.Kp_i=(P.Ld+P.Lq)/2*P.current_bandwidth;P.Ki_i=P.Rs*P.current_bandwidth;
P.motor_design_id=m.design_id;cfg.controller=P;cfg.plant.motor_design_id=m.design_id;
cfg.motor_design=struct('design_id',m.design_id,'mode',mode,'accepted_parameter_gate',accepted,...
 'physical_rating_verified',false,'resource_fairness_verified',false,'source',file);
model=coord.predictor(P); % Forces matrix construction from the new grouped data.
info=struct('design_id',m.design_id,'Jeq_nominal_kg_m2',P.Jbeta+sum(P.J.*P.N.^2),...
 'mapped_fields',{target},'prediction_A',model.A,'capability_torque_constant',P.N.*P.Kt,...
 'thermal_link_design_id',m.design_id,'mode',mode,'accepted_parameter_gate',accepted);
end
