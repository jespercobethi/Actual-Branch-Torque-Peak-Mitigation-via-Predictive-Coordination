b4_settings=settings;
root=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));setup_g1();jobspec=jsondecode(fileread(fullfile(root,'config/bounded_msvc4_protocol.json')));params=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(params);
out=fullfile(root,'results/csim_compatible');raw=fullfile(out,'trajectories');win=fullfile(out,'windows');assert(~isfolder(out));mkdir(raw);mkdir(win);rows={};
for number=1:96
 job=jobspec.jobs(number);label=[job.case_id '__blade_handoff'];meta=load(['E:/B_remaining_optimization_20261109_v4/csim/inputs/' job.case_id '_metadata.mat']);cfg=meta.cfg;cache=meta.cache;
 old='fresh_monitor_msvc';if job.outer_interval,old='fresh_outer_interval_msvc';end;z=load(fullfile(root,'results',old,[label '.mat']),'r');base=z.r;
 a=csimpost.read_output(['E:/B_remaining_optimization_20261109_v4/csim/outputs/' job.case_id '.bin']);
 r=struct('t',base.t,'x',a.x,'beta',a.x(:,13),'beta_dot',a.x(:,14),'beta_ref',base.beta_ref,'tau',a.tau,'Te',a.Te,'Ud',a.voltage(:,[1 3 5]),'Uq',a.voltage(:,[2 4 6]),'iq_ref',a.iq_applied,'voltage_saturated',logical(a.saturated),'energy',a.energy,'sampled_power',a.sampled_power,'cfg',cfg,'signal_timing','states/tau at t; inputheld onfollowinginterval; finalstatehasnoinput');
 r.capacity_true=base.capacity_true;r.capacity_reported=base.capacity_reported;r.iq_ref_requested=a.iq_requested;r.ud_cmd=a.raw_voltage(:,[1 3 5]);r.uq_cmd=a.raw_voltage(:,[2 4 6]);r.measurements=a.measurements;r.load=base.load;r.event_log=cfg.scenario;r.b_variant='blade_handoff';r.b_nodes_s=params.nodes_s;
 r.b_timing_scope='IndependentC fullnumerical1msperiodincluding10PI+plantRK4; rawreferencevaluespreloaded; standaloneoutercontrollernotseparatelytimed; nohardwareWCET';r.capacity_semantics='True localdq reference limit; actualcurrentelectricaltransientsnotstateclipped';r.csim_full_numeric_period_ms=a.period_ms;
 motion=cell(1,6000);
 for k=1:6000
  d=g1switch.format_diag(a.packet(k,:)',cache,'blade_handoff');d.g4_monitor_predictions=reshape(a.monitor(k,:),3,5);d.g4_monitor_correction=reshape(a.correction(k,:),3,5);d.g4_monitor_weight=1;d.b_full_control_seconds=NaN;d.csim_full_numeric_period_s=a.period_ms(k)/1000;d.t=r.t(1+(k-1)*10);
  if job.outer_interval,d.g4_outer_lower_Nm=reshape(a.outer_lower(k,:),3,5);d.g4_outer_upper_Nm=reshape(a.outer_upper(k,:),3,5);end
  motion{k}=d;
 end
 r.motion=[motion{:}];row=bweek4.evaluate(r,'blade_handoff',o);row.monitor_cohort=job.cohort;row.wall_seconds=NaN;
 save(fullfile(raw,[label '.mat']),'r','row','-v7');csimpost.commit_windows(r,a,meta.starts,win,label);rows{end+1}=row;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
 bweek2.write_json(fullfile(root,'evidence/csim_compatibility_progress.json'),struct('completed',number,'total',96,'case_id',job.case_id));fprintf('CSIM_MATLAB_COMPATIBLE %d/96 %s\n',number,job.case_id);clear a r base z meta motion;
end
[~,native]=inmem('-completenames');assert(~any(contains(native,'frozen_msvc_')));
bweek2.write_json(fullfile(root,'evidence/csim_compatibility_numeric_done.json'),struct('tasks',96,'no_custom_MEX_loaded_or_executed',true,'new_statistical_units',0,'all_windows_compatible_saved',true));clear mex;
