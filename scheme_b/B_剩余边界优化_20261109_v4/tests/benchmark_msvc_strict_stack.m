function benchmark_msvc_strict_stack(root)
addpath(fullfile(root,'src'));setup_g1();addpath(fullfile(root,'native/bin/msvc3'));cd(root);
p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);old=fullfile(fileparts(root),'G1_控制性能修复_20261109_v3');
a=load(fullfile(old,'results/handoff_probe/D003__blade_handoff.mat'),'r');b=load(fullfile(old,'results/handoff_full/D007__blade_handoff.mat'),'r');cases={a.r,b.r};
bound_table=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');
protocol=struct('status','DECLARED_BEFORE_STRICT_MSVC_TIMING','code_warmup_outer_periods',10000,'measured_trials',3,'outer_periods_per_trial',10000,...
 'all_instance_first_periods_in_measured_trials_included',true,'all_raw_periods',40000,'filtering','Only complete code warmup trial0 excluded by design; no per-period latency filtering',...
 'scope','Sensor/reference/report assembly, complete controller and complementary monitor, outer hull of both frozen forecast intervals, clipping of computed outerIQ by local actual cap, ten chronological PI calls, physical voltage projection and applied-voltage integral back-calculation. Plant ODE, trace reads/cache construction and logger formatting outside timer.',...
 'physical_local_cap_or_bus_leaked_to_outer_controller',false,'baseline_PI_references_reused_in_computation',false,'p99_max_ms',.8,'all_measured_max_ms',1,'hardware_WCET_certified',false);
bweek2.write_json(fullfile(root,'config/msvc_strict_timing_protocol.json'),protocol);
outer=zeros(40000,1);stack=outer;maximum_voltage_difference=0;digest=0;unknown_diagnostic_count=0;
for trial=0:3
 offset=trial*10000;
 for c=1:2
  r=cases{c};count=6000;if c==2,count=4000;end
  cache=gmonnoclr.make_cache(r.cfg.controller,p.nodes_s,o,'blade_handoff');state=zeros(0,1);ms=zeros(0,1);integral=zeros(2,3);
  for k=1:count
   ix=1+(k-1)*10;timer=tic;frame=r.measurements(ix,:)';ref=pitch.reference(r.t(ix),r.cfg.scenario);reported=r.capacity_reported(ix,:);
   [iq,state,packet,ms,mp,md]=gmonmsvc.step_frame(frame,[ref.beta;ref.speed],reported,cache,state,ms,1);
   [lower,upper]=gbounds.forecast_intervals(reshape(packet(cache.diag.PREDICTIONS),3,5),mp,packet(cache.diag.CONTEXT),bound_table.c);
   outer(offset+k)=toc(timer)*1000;voltage=zeros(2,3,10);
   for q=0:9
    index=ix+q;frame=r.measurements(index,:)';applied=max(min(iq,r.capacity_true(index,:)),-r.capacity_true(index,:));
    [u,integral,raw,saturated]=frozen_msvc_current(frame,double(applied(:)),cache.params,integral,r.cfg.numerics.Ts); %#ok<ASGLU>
    if r.cfg.plant.Udc~=r.cfg.controller.Udc
     before=u;factor=min(1,(r.cfg.plant.Udc/sqrt(3))./max(hypot(u(1,:),u(2,:)),eps));u=u.*factor;
     integral=integral+r.cfg.numerics.Ts*r.cfg.controller.Kaw_i*(u-before);
    end
    voltage(:,:,q+1)=u;
   end
   stack(offset+k)=toc(timer)*1000;
   % Consume all returned numerical products after the timer; never filter timings.
   unknown=~isfinite(packet);assert(sum(unknown)==double(k==1)&&~any(isinf(packet)),'Unexpected nonfinite diagnostic');
   unknown_diagnostic_count=unknown_diagnostic_count+sum(unknown);
   digest=digest+sum(packet(~unknown))+sum(mp,'all')+sum(md,'all')+sum(voltage,'all')+sum(iq)+sum(lower,'all')+sum(upper,'all');
   if trial==0
    expected=permute(cat(3,r.Ud(ix:ix+9,:),r.Uq(ix:ix+9,:)),[3 2 1]);
    maximum_voltage_difference=max(maximum_voltage_difference,max(abs(voltage-expected),[],'all'));
   end
  end
  offset=offset+count;
 end
end
assert(maximum_voltage_difference<1e-7&&isfinite(digest),'versioned:timing_equivalence','Timed full stack did not reproduce physical voltage');
trial_col=repelem((0:3)',10000);period=repmat((1:10000)',4,1);
writetable(table(trial_col,period,outer,stack,'VariableNames',{'trial','period','outer_ms','serial_stack_ms'}),fullfile(root,'reports/msvc_strict_stack_all40000.csv'));
q=sort(stack(trial_col>0));trials=repmat(struct('trial',0,'p99_ms',0,'max_ms',0,'pass',false),1,3);
for t=1:3
 v=sort(stack(trial_col==t));trials(t)=struct('trial',t,'p99_ms',v(9900),'max_ms',max(v),'pass',v(9900)<=.8&&max(v)<=1);
end
report=struct('status','STRICT_MSVC_STACK_TIMING_NUMERIC_COMPLETE_PENDING_PROCESS_EXIT','measured_updates',30000,'raw_updates',40000,...
 'p99_ms',q(29700),'maximum_ms',max(q),'all_three_trials_pass',all([trials.pass]),'trials',trials,'all_measured_first_periods_included',true,...
 'all40000_including_first_cold_code_warmup_max_ms',max(stack),'all40000_including_cold_code_warmup_pass',max(stack)<=1,...
 'maximum_physical_voltage_difference_V',maximum_voltage_difference,'numeric_output_digest',digest,'initial_consistency_unknown_values_preserved',unknown_diagnostic_count,'outlier_filter_count',0,'hardware_WCET_certified',false);
bweek2.write_json(fullfile(root,'evidence/msvc_strict_stack_timing.json'),report);disp(report);
end
