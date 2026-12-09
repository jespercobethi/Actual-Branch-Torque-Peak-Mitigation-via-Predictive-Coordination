function domain_features(stage)
root=setup_g1();in=fullfile(root,'results',stage);out=fullfile(root,'results',[stage '_windows']);
files=dir(fullfile(in,'*.mat'));assert(~isempty(files));
for k=1:numel(files)
 source=fullfile(in,files(k).name);[~,label]=fileparts(source);q=load(source,'r');r=q.r;
 errors=readtable(fullfile(out,[label '_errors.csv']));starts=unique(errors.start_s);rows={};
 for j=1:numel(starts)
  t=starts(j);ix=round(t/r.cfg.numerics.Ts)+1;mi=round(t/r.cfg.numerics.motion_period)+1;
  d=r.motion(mi);ym=pitch.measurements(r.measurements(ix,:)',3);cap=r.capacity_reported(ix,:);
  rows{end+1}=struct('case_id',r.cfg.b_case_id,'variant',r.b_variant,'start_s',t,'context',d.w4_context,...
   'raw_error_deg',d.w4_raw_error_deg,'blade_speed_deg_s',d.w4_speed_deg_s,...
   'received_capacity_min_A',min(cap),'received_capacity_max_A',max(cap),...
   'slow_support_utilization',d.w4_support_utilization,'consistency_residual_Nm',d.w4_consistency_residual_Nm,...
   'measured_dq_peak_A',max(hypot(ym.id,ym.iq)),'estimated_branch_torque_peak_Nm',max(abs(d.estimated_branch_torque)),...
   'fast_support_utilization',abs(d.g1_fast_load_estimate_Nm)/max(d.w4_support_capacity_Nm,1));
 end
 writetable(struct2table([rows{:}]),fullfile(out,[label '_features.csv']));
 fprintf('DOMAIN %s %d/%d %s\n',stage,k,numel(files),label);
end
bweek2.write_json(fullfile(root,'evidence',[stage '_domain_features.json']),struct('status','COMPLETE','trajectories',numel(files),'scope','Observed/controller-available features only; no true parameter/torque/future event used for domain features'));
end
