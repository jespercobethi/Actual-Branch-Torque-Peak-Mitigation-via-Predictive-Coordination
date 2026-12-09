function benchmark_fixed_state(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));o=g1switch.options(p);old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
a=load(fullfile(old,'results/handoff_probe/D003__blade_handoff.mat'),'r');b=load(fullfile(old,'results/handoff_full/D007__blade_handoff.mat'),'r');cases={a.r,b.r};
% Validate fixed-size initialization against the original empty-state API.
r=a.r;cache=g1switch.make_cache(r.cfg.controller,p.nodes_s,o,'blade_handoff');s0=zeros(0,1);ms0=s0;[s1,ms1]=gmonrt.initialize(cache);maxiq=0;maxpred=0;
for k=1:6000
 ix=1+(k-1)*10;frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);cap=r.capacity_reported(ix,:);
 [u0,s0,packet0,ms0,p0,d0]=gmon.step_frame(frame,[ref.beta;ref.speed],cap,cache,s0,ms0,m.weight); %#ok<ASGLU>
 [u1,s1,packet1,ms1,p1,d1]=gmonrt.step_frame(frame,[ref.beta;ref.speed],cap,cache,s1,ms1,m.weight); %#ok<ASGLU>
 maxiq=max(maxiq,max(abs(u0-u1)));maxpred=max(maxpred,max(abs(p0-p1),[],'all'));assert(isequal(s0,s1)&&maxiq==0&&maxpred<1e-4);
end
bweek2.write_json(fullfile(root,'evidence/fixed_state_equivalence.json'),struct('updates',6000,'actor_state_exact',true,'iq_difference_A',maxiq,'monitor_prediction_difference_Nm',maxpred,'initialization_does_not_execute_an_extra_control_update',true));
outer=zeros(40000,1);stack=outer;
for trial=0:3
 [x,y]=pass(cases,o,p.nodes_s,m.weight);ix=trial*10000+(1:10000);outer(ix)=x;stack(ix)=y;
end
trial_col=repelem((0:3)',10000);writetable(table(trial_col,repmat((1:10000)',4,1),outer,stack,'VariableNames',{'trial','period','outer_ms','serial_stack_ms'}),fullfile(root,'reports/fixed_state_all_40000_periods.csv'));
trials=repmat(struct('trial',0,'p99_ms',0,'max_ms',0,'first_period_ms',0,'pass',false),1,3);
for trial=1:3
 q=stack(trial_col==trial);z=sort(q);trials(trial)=struct('trial',trial,'p99_ms',z(9900),'max_ms',max(q),'first_period_ms',q(1),'pass',z(9900)<=.8&&max(q)<=1);
end
q=stack(trial_col>0);z=sort(q);
report=struct('status','FIXED_DIMENSION_STATE_INITIALIZATION_INCLUSIVE_SERIAL_STACK_TEST','code_warmup_updates',10000,'measured_updates',30000,...
 'trials',trials,'p99_ms',z(29700),'max_ms',max(q),'all_trials_including_first_period_pass',all([trials.pass]),'initialization_periods_excluded_from_measured_trials',0,...
 'outliers_removed',0,'controller_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/g1_handoff_controller_mex.mexw64')),...
 'monitor_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/b4_monitor_mex.mexw64')),...
 'scope','Original outer controller, all causal monitor predictions, complete numerical diagnostics and ten chronological local PI updates. Fixed matrices and cache/state allocation before entry, exactly as original fixed-matrix cache setup. First-frame monitor initialization arithmetic remains INSIDE the timer.',...
 'state_initialization_change','Allocate original zero actor state at its final118-element shape; original initialized flag remains0. Allocate3-element monitor state and set it from current measurement within first timed call. No reference/time/resource change; no extra actuator update.',...
 'hardware_WCET_certified',false);
bweek2.write_json(fullfile(root,'evidence/fixed_state_timing.json'),report);disp(report);
end
function [outer,stack]=pass(cases,o,h,weight)
outer=zeros(10000,1);stack=outer;offset=0;
for j=1:2
 r=cases{j};count=6000;if j==2,count=4000;end
 cache=g1switch.make_cache(r.cfg.controller,h,o,'blade_handoff');[state,ms]=gmonrt.initialize(cache);integral=zeros(2,3);
 for k=1:count
  ix=1+(k-1)*10;timer=tic;frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);cap=r.capacity_reported(ix,:);
  [~,state,packet,ms,mp,md]=gmonrt.step_frame(frame,[ref.beta;ref.speed],cap,cache,state,ms,weight); %#ok<ASGLU>
  outer(offset+k)=toc(timer)*1000;
  for n=0:9
   frame=r.measurements(ix+n,:)';[~,integral,raw,saturated]=g1_handoff_current_mex(frame,r.iq_ref(ix+n,:)',cache.params,integral,r.cfg.numerics.Ts); %#ok<ASGLU>
  end
  stack(offset+k)=toc(timer)*1000;
 end
 offset=offset+count;
end
end
