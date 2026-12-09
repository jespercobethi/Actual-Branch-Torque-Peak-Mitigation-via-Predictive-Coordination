function extract_week4_events()
root=bweek4.setup();out=fullfile(root,'results/events');if ~isfolder(out),mkdir(out);end
files=[dir(fullfile(root,'results/observed_baselines/*__*.mat'));dir(fullfile(root,'results/ablations/*__*.mat'))];assert(numel(files)==24);
events={};summary={};
for k=1:numel(files)
 file=fullfile(files(k).folder,files(k).name);z=load(file,'r');r=z.r;P=r.cfg.controller;p=r.cfg.plant;d=r.motion;
 dc=r.cfg.numerics.motion_period;every=round(dc/r.cfg.numerics.Ts);ix=1:every:size(r.Ud,1);t=r.t(ix);
 J=p.Jbeta+sum(p.J.*p.N.^2);Jnom=P.Jbeta+sum(P.J.*P.N.^2);
 truefriction=sum(r.x(ix,2:4:12).*p.b.*p.N,2)+p.bbeta*r.beta_dot(ix);
 actualU=sum(r.Te(ix,:).*p.N,2);deficit=r.load(ix)+truefriction-actualU;acceleration=-deficit/J;
 v=(r.beta_dot(ix)*p.Jbeta+sum(r.x(ix,2:4:12).*p.J.*p.N,2))/J;
 observer=vertcat(d.estimated_branch_torque);esterror=max(abs(observer-r.tau(ix,:)),[],2);
 physerror=0;
 for j=1:50:numel(ix)
  [pp,M]=pitch.scenario_at(t(j),r.cfg);dx=pitch.plant_rhs(t(j),r.x(ix(j),:)',zeros(2,3),pp,M);
  fromdx=(p.Jbeta*dx(end)+sum(p.J.*p.N.*dx(2:4:12)'))/J;physerror=max(physerror,abs(fromdx-acceleration(j)));
 end
 T=table(t,ix', [d.request]',[d.w4_base_total_Nm]',[d.feasible]',[d.authority]',...
  r.beta_ref(ix)*180/pi,[d.beta_governed]'*180/pi,r.beta(ix)*180/pi,r.beta_dot(ix)*180/pi,...
  -Jnom*[d.disturbance_accel]',r.load(ix),actualU,truefriction,deficit,v,acceleration,esterror,...
  observer(:,1),observer(:,2),observer(:,3),r.tau(ix,1),r.tau(ix,2),r.tau(ix,3),...
  'VariableNames',{'time_s','raw_state_index','request_Nm','base_total_Nm','applied_total_Nm','authority',...
  'raw_reference_deg','governed_reference_deg','blade_angle_deg','blade_speed_deg_s','estimated_load_Nm','true_load_Nm',...
  'true_electromagnetic_output_sum_Nm','true_friction_Nm','true_torque_deficit_Nm','true_common_velocity_rad_s',...
  'true_common_acceleration_rad_s2','max_observer_error_Nm','estimated_tau1_Nm','estimated_tau2_Nm','estimated_tau3_Nm',...
  'actual_tau1_Nm','actual_tau2_Nm','actual_tau3_Nm'});
 writetable(T,fullfile(out,[r.cfg.b_case_id '__' r.b_variant '_timeline.csv']));
 first=find(abs([d.w4_applied_total_change_Nm])>.02,1);heavy=r.cfg.scenario.load_schedule(find(r.cfg.scenario.load_schedule(:,2)>=180000,1),1);
 [~,peak]=max(max(abs(r.tau(ix,:)),[],2));[~,obs]=max(esterror);
 after=t>=heavy;if ~isempty(first),after=t>=t(first);end
 reverse=find(after&r.beta_dot(ix)<-.05*pi/180,1);
 eventidx={first,reverse,obs,peak};names={'first_applied_total_change','first_reverse_after_intervention_or_heavy','max_observer_error','sampled_torque_peak'};
 for e=1:numel(names)
  at=eventidx{e};if isempty(at),continue;end
  events{end+1}=struct('case_id',r.cfg.b_case_id,'variant',r.b_variant,'event',names{e},'time_s',t(at),'motion_index',at,'raw_state_index',ix(at),...
   'beta_deg',r.beta(ix(at))*180/pi,'raw_error_deg',(r.beta(ix(at))-r.beta_ref(ix(at)))*180/pi,...
   'speed_deg_s',r.beta_dot(ix(at))*180/pi,'true_torque_deficit_Nm',deficit(at),'observer_error_Nm',esterror(at),'source_mat',file);
 end
 mask=t>=heavy;summary{end+1}=struct('case_id',r.cfg.b_case_id,'variant',r.b_variant,...
  'positive_deficit_impulse_after_heavy_Nms',sum(max(deficit(mask),0))*dc,'minimum_true_common_velocity_deg_s',min(v)*180/pi,...
  'max_momentum_identity_error_rad_s2',physerror,'max_observer_error_Nm',max(esterror));
end
writetable(struct2table([events{:}]),fullfile(out,'events.csv'));S=struct2table([summary{:}]);writetable(S,fullfile(out,'mechanism_summary.csv'));
bweek2.write_json(fullfile(out,'audit.json'),struct('trajectories',height(S),'momentum_identity_max_error',max(S.max_momentum_identity_error_rad_s2),...
 'scope','True quantities used offline only. Timelines sampled at 1ms; peak metrics in main tables use full 0.1ms trajectory.'));
assert(max(S.max_momentum_identity_error_rad_s2)<1e-9);fprintf('EVENTS_COMPLETE %d trajectories\n',height(S));
end
