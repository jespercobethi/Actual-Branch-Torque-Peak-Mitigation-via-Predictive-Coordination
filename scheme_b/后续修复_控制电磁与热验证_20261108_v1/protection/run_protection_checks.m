function run_protection_checks(root)
addpath(fullfile(root,'src'));setup_repair();addpath(fullfile(root,'protection'));
cfg=coord.case_config('C02');P=cfg.controller;
full=task_feasibility(180000,[80 80 80],P,0);
limited=task_feasibility(180000,[80 80 48],P,0);
moving=task_feasibility(180000,[80 80 80],P,pi/180);
assert(strcmp(full.status,'NOMINAL_STATIC_HOLD_NOT_EXCLUDED'));
assert(strcmp(limited.status,'NOMINAL_STATIC_HOLD_INFEASIBLE'));
assert(strcmp(moving.status,'MOVING_STATIC_CERTIFICATE_NOT_APPLICABLE'));
limits=struct('actual_dq_trip_A',100,'trip_delay_s',0,'beta_min_rad',-5*pi/180,...
 'beta_max_rad',5*pi/180,'motor_speed_limit_rpm',600,'dq_reference_limit_A',[80 80 80]);
x=zeros(14,1);x(4)=120;y=pitch.measurements(x,3);
[ref,state,event]=conditional_protection(y,[80 80 80],[],1e-4,limits);
assert(ref(1)==0&&state.tripped(1)&&event.force_task_failure&&x(4)==120);
[u,~,~]=pitch.current_controller(y,ref,P,[],1e-4);
h=1e-4;p=cfg.plant;k1=pitch.plant_rhs(0,x,u,p,0);k2=pitch.plant_rhs(0,x+h*k1/2,u,p,0);
k3=pitch.plant_rhs(0,x+h*k2/2,u,p,0);k4=pitch.plant_rhs(0,x+h*k3,u,p,0);
xn=x+h/6*(k1+2*k2+2*k3+k4);
assert(xn(4)>100&&xn(4)<120,'Protection must retain the physical current transient');
yz=pitch.measurements(zeros(14,1),3);[rz,~,ez]=conditional_protection(yz,[10 10 10],[],h,limits);
assert(all(rz==10)&&~ez.force_task_failure,'Zero trip delay must not trip an in-limit sample');
ym=yz;ym.beta=6*pi/180;[rm,~,em]=conditional_protection(ym,[10 10 10],[],h,limits);
assert(all(rm==0)&&em.force_task_failure);
report=struct('status','PASS_NAMED_MODEL_MODULE_CHECKS','checks',7,'nominal_static_full_margin_Nm',full.margin_Nm,...
 'nominal_static_reduced_margin_Nm',limited.margin_Nm,'current_before_trip_A',120,'current_after_one_dynamic_step_A',xn(4),...
 'task_failure_retained',true,'state_not_clipped',true,'real_drive_protection_complete',false,...
 'limits_evidence','HYPOTHETICAL_TEST_BOUNDARIES','all_policy_protected_closed_loop_validation_complete',false);
bweek2.write_json(fullfile(root,'evidence/protection_module_checks.json'),report);disp(report);
end
