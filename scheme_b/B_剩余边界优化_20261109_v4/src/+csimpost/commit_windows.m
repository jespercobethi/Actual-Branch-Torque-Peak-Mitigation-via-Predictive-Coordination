function commit_windows(r,a,starts,out,label)
h=[.001 .005 .01 .02 .03];ni=round(h/.0001)+1;rows={};nr={};checks={};windows={};features={};
for k=1:numel(starts)
 t0=starts(k);mi=round(t0/.001)+1;ix=round(t0/.0001)+1;d=r.motion(mi);actual=a.held_tau(ni,:,k)';pred=d.b_node_predictions;errors=actual-pred;newerrors=actual-d.g4_monitor_predictions;
 windows{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'held_U_Nm',d.U_requested,'predictions_Nm',pred,'actual_tau_Nm',actual,'held_tau_Nm',a.held_tau(:,:,k)); %#ok<AGROW>
 checks{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'current_reconstruction_error_V',a.held_current_check(k),'passed',a.held_current_check(k)<1e-8); %#ok<AGROW>
 for j=1:5
  rows{end+1}=struct('case_id',r.cfg.b_case_id,'split',r.cfg.w3_split,'start_s',t0,'node_s',h(j),'error_1_Nm',errors(1,j),'error_2_Nm',errors(2,j),'error_3_Nm',errors(3,j),'max_abs_error_Nm',max(abs(errors(:,j)))); %#ok<AGROW>
  nr{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'node_s',h(j),'context',d.w4_context,'error_1_Nm',newerrors(1,j),'error_2_Nm',newerrors(2,j),'error_3_Nm',newerrors(3,j),'max_abs_error_Nm',max(abs(newerrors(:,j)))); %#ok<AGROW>
 end
 y=pitch.measurements(r.measurements(ix,:)',3);cap=r.capacity_reported(ix,:);
 features{end+1}=struct('case_id',r.cfg.b_case_id,'start_s',t0,'context',d.w4_context,'raw_error_deg',d.w4_raw_error_deg,'blade_speed_deg_s',d.w4_speed_deg_s,'received_capacity_min_A',min(cap),'received_capacity_max_A',max(cap),'slow_support_utilization',d.w4_support_utilization,'consistency_residual_Nm',d.w4_consistency_residual_Nm,'measured_dq_peak_A',max(hypot(y.id,y.iq)),'estimated_branch_torque_peak_Nm',max(abs(d.estimated_branch_torque)),'fast_support_utilization',abs(d.g1_fast_load_estimate_Nm)/max(d.w4_support_capacity_Nm,1),'monitor_correction_1ms_Nm',max(abs(d.g4_monitor_correction(:,1)))); %#ok<AGROW>
end
T=struct2table([rows{:}]);T_monitor=struct2table([nr{:}]);C=struct2table([checks{:}]);F=struct2table([features{:}]);assert(all(C.passed));save(fullfile(out,[label '.mat']),'T','T_monitor','C','windows','-v7');
writetable(T,fullfile(out,[label '_legacy_errors.csv']));writetable(T_monitor,fullfile(out,[label '_monitor_errors.csv']));writetable(F,fullfile(out,[label '_features.csv']));
end
