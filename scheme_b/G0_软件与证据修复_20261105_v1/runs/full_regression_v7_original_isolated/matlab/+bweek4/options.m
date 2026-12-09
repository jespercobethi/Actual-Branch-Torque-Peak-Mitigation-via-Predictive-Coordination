function o=options(root,variant,cfg)
p=jsondecode(fileread(fullfile(root,'config/protocol.json')));m=jsondecode(fileread(fullfile(root,'config/week3_margin.json')));
signature=bweek4.validate_calibration_contract(root,p);
o=struct('limit_Nm',p.limit_Nm,'margin_Nm',repmat(m.margin_Nm(:)',3,1),'audit_margin_Nm',repmat(m.margin_Nm(:)',3,1),'guard',p.guard);
o.contract_signature=signature;o.diagnostics=p.g0_diagnostics;
o.context_margin=[];o.monitor_threshold=[Inf Inf];
if contains(variant,'context')||strcmp(variant,'guard_global')
 c=jsondecode(fileread(fullfile(root,'config/context_calibration.json')));assert(strcmp(c.status,'FROZEN_FROM_CALIBRATION_ONLY'));
 o.context_margin=c.margin_Nm;o.monitor_threshold=c.consistency_threshold_Nm;
 if strcmp(variant,'guard_global'),o.margin_Nm=repmat(c.global_margin_Nm(:)',3,1);end
end
if ismember(variant,{'reference_replay','request_replay'})
 file=fullfile(root,'results/observed_baselines',['observed_' cfg.b_case_id '__window_cost.mat']);
 z=load(file,'r');d=z.r.motion;o.replay=struct('beta',[d.beta_governed],...
  'vg',[d.w4_reference_vg],'accel',[d.w4_reference_accel],'request',[d.request]);
end
end
