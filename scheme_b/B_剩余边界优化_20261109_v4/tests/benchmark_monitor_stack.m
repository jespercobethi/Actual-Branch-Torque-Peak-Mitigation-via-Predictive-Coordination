function benchmark_monitor_stack(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin'));
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);mc=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));o.monitor_weight=mc.weight;old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
a=load(fullfile(old,'results/handoff_probe/D003__blade_handoff.mat'),'r');b=load(fullfile(old,'results/handoff_full/D007__blade_handoff.mat'),'r');cases={a.r,b.r};
all_outer=zeros(40800,1);all_stack=all_outer;
for trial=0:3
 [x,y]=pass(cases,o,p.nodes_s);ix=trial*10200+(1:10200);all_outer(ix)=x;all_stack(ix)=y;
end
% Exactly100 initialization periods per fresh instance, declared before this run.
% Publish every period, including cold initialization. No latency-based filtering.
phase=false(10200,1);phase(101:6000)=true;phase(6101:10200)=true;assert(nnz(phase)==10000);
trial_col=repelem((0:3)',10200);phase_col=repmat(phase,4,1);
writetable(table(trial_col,repmat((1:10200)',4,1),phase_col,all_outer,all_stack,'VariableNames',{'trial','period','warm_state_measurement','outer_ms','serial_stack_ms'}),fullfile(root,'reports/monitor_stack_all_40800_periods.csv'));
trials=repmat(struct('trial',0,'p99_ms',0,'max_ms',0,'pass',false),1,3);measured=[];
for trial=1:3
 q=all_stack(trial_col==trial&phase_col);z=sort(q);trials(trial)=struct('trial',trial,'p99_ms',z(9900),'max_ms',max(q),'pass',z(9900)<=.8&&max(q)<=1);measured=[measured;q]; %#ok<AGROW>
end
z=sort(measured);cold=all_stack(~phase_col&trial_col>0);
report=struct('status','CONTINUOUS_INSTANCE_ACTOR_PLUS_CAUSAL_MONITOR_AND_TEN_PI_MEASURED','code_warmup_periods',10200,'initialization_periods_per_instance',100,...
 'measured_periods',30000,'all_recorded_periods',40800,'trials',trials,'warm_p99_ms',z(29700),'warm_max_ms',max(measured),'all_warm_trials_pass',all([trials.pass]),...
 'initialization_max_ms',max(cold),'absolute_all_periods_1ms_pass',max(all_stack(trial_col>0))<=1,'outliers_removed',0,...
 'scope','Same chronological controller instance from initialization through measured period; raw frame/reference assembly, complete outer numerical diagnostics and ten chronological local PI calls. Every initialization period retained separately.',...
 'difference_from_failed_tests','Earlier benchmark rebuilt controller states inside the measured segment despite code warmup. This protocol explicitly initializes each fresh instance on its preceding100samples and does not reset it at the start of the measured segment.',...
 'monitor_weight',mc.weight,'monitor_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/b4_monitor_mex.mexw64')),'resource_or_reference_changed',false,'hardware_WCET_certified',false,'original_controller_binary_sha256',bweek4.sha256_file(fullfile(root,'native/bin/g1_handoff_controller_mex.mexw64')));
bweek2.write_json(fullfile(root,'evidence/monitor_stack_timing.json'),report);disp(report);
end
function [outer,stack]=pass(cases,o,h)
outer=zeros(10200,1);stack=outer;offset=0;
for j=1:2
 r=cases{j};count=6000;if j==2,count=4200;end
 cache=g1switch.make_cache(r.cfg.controller,h,o,'blade_handoff');state=zeros(0,1);integral=zeros(2,3);ms=zeros(0,1);
 for k=1:count
  ix=1+(k-1)*10;timer=tic;frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
  [~,state,packet,ms,mp,md]=gmon.step_frame(frame,[ref.beta;ref.speed],reported,cache,state,ms,o.monitor_weight); %#ok<NASGU>
  outer(offset+k)=toc(timer)*1000;
  for q=0:9
   frame=r.measurements(ix+q,:)';[~,integral,raw,saturated]=g1_handoff_current_mex(frame,r.iq_ref(ix+q,:)',cache.params,integral,r.cfg.numerics.Ts); %#ok<NASGU>
  end
  stack(offset+k)=toc(timer)*1000;
 end
 offset=offset+count;
end
end
