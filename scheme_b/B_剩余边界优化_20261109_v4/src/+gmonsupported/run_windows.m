function run_windows()
root=setup_g1();out=fullfile(root,'results/fresh_monitor_supported_windows');assert(~isfolder(out));mkdir(out);files=dir(fullfile(root,'results/fresh_monitor_supported/*.mat'));assert(numel(files)==56);h=[.001 .005 .01 .02 .03];total=0;
for i=1:56
 source=fullfile(files(i).folder,files(i).name);[~,label]=fileparts(source);receipt=jsondecode(fileread(strrep(source,'.mat','.DONE.json')));assert(strcmp(receipt.sha256,bweek4.sha256_file(source)));
 q=load(source,'r');r=q.r;[rows,windows,checks]=g1audit.held_error(r,h);T=struct2table([rows{:}]);C=struct2table([checks{:}]);assert(all(C.passed));nr={};features={};
 for k=1:numel(windows)
  w=windows{k};mi=round(w.start_s/.001)+1;ix=round(w.start_s/.0001)+1;d=r.motion(mi);errors=w.actual_tau_Nm-d.g4_monitor_predictions;
  for j=1:5,nr{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',w.start_s,'node_s',h(j),'context',d.w4_context,'error_1_Nm',errors(1,j),'error_2_Nm',errors(2,j),'error_3_Nm',errors(3,j),'max_abs_error_Nm',max(abs(errors(:,j))));end %#ok<AGROW>
  y=pitch.measurements(r.measurements(ix,:)',3);cap=r.capacity_reported(ix,:);
  features{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',w.start_s,'context',d.w4_context,'raw_error_deg',d.w4_raw_error_deg,'blade_speed_deg_s',d.w4_speed_deg_s,...
   'received_capacity_min_A',min(cap),'received_capacity_max_A',max(cap),'slow_support_utilization',d.w4_support_utilization,'consistency_residual_Nm',d.w4_consistency_residual_Nm,...
   'measured_dq_peak_A',max(hypot(y.id,y.iq)),'estimated_branch_torque_peak_Nm',max(abs(d.estimated_branch_torque)),...
   'fast_support_utilization',abs(d.g1_fast_load_estimate_Nm)/max(d.w4_support_capacity_Nm,1),'monitor_correction_1ms_Nm',max(abs(d.g4_monitor_correction(:,1)))); %#ok<AGROW>
 end
 T_monitor=struct2table([nr{:}]);F=struct2table([features{:}]);target=fullfile(out,[label '.mat']);save(target,'T','T_monitor','C','windows','-v7');
 writetable(T,fullfile(out,[label '_legacy_errors.csv']));writetable(T_monitor,fullfile(out,[label '_monitor_errors.csv']));writetable(F,fullfile(out,[label '_features.csv']));
 bweek2.write_json(fullfile(out,[label '.DONE.json']),struct('mat_sha256',bweek4.sha256_file(target),'source_mat_sha256',receipt.sha256,'windows',height(C),'node_rows',height(T)));
 total=total+height(C);bweek2.write_json(fullfile(root,'evidence/fresh_monitor_supported_windows_progress.json'),struct('completed_trajectories',i,'total_windows',total));fprintf('FRESH WINDOWS %d/56\n',i);
end
end
