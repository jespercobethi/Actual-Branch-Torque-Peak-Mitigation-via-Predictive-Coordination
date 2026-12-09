function row=evaluate(r,variant)
row=study.evaluate(r);row.legacy_software_failure=row.failure;
row.method_id=variant;row.variant=variant;row.case_id=r.cfg.b_case_id;
d=r.motion;dt=r.cfg.numerics.Ts;n=size(r.Ud,1);dc=r.cfg.numerics.motion_period;
row.source_index=r.cfg.b_source_index;row.scenario_class=r.cfg.sample.class;
row.shifted_case=startsWith(row.case_id,'S');
row.output_limit_Nm=d(1).b_output_limit_Nm;
row.output_infeasible_steps=sum([d.b_output_infeasible]);
row.output_fallback_steps=sum([d.b_output_fallback]);
row.nominal_prediction_excess_peak_Nm=max([d.b_nominal_output_excess_Nm]);
row.current_estimate_excess_steps=sum([d.b_current_estimated_excess_Nm]>1e-6);
row.min_governor_authority=min([d.authority]);
row.governor_active_duration_s=sum([d.authority]<.999)*dc;
excess=max(abs(r.tau)-row.output_limit_Nm,0);
row.actual_output_excess_peak_Nm=max(excess(:));
mask=excess(1:n,:)>1e-6;
row.actual_output_excess_branch_time_s=sum(mask(:))*dt;
row.actual_output_excess_any_branch_time_s=sum(any(mask,2))*dt;
v=excess(1:n,:);row.actual_output_excess_integral_Nms=sum(v(:))*dt;
times=sort([d.b_full_control_seconds]*1000);
row.instrumented_full_control_p50_ms=times(ceil(.5*numel(times)));
row.instrumented_full_control_p95_ms=times(ceil(.95*numel(times)));
row.instrumented_full_control_max_ms=max(times);
row.control_updates=numel(d);
refend=r.cfg.scenario.reference_start+r.cfg.scenario.reference_duration;
ok=abs((r.beta(1:n)-r.beta_ref(1:n))*180/pi)<=.05 & abs(r.beta_dot(1:n)*180/pi)<=.05 & r.t(1:n)>=refend;
edges=diff([false;ok;false]);starts=find(edges==1);ends=find(edges==-1)-1;
findok=find((ends-starts+1)*dt>=.2,1);
row.completion_observed=~isempty(findok);
if row.completion_observed
 row.completion_entry_s=r.t(starts(findok));row.completion_confirmed_s=row.completion_entry_s+.2;
 row.completion_delay_after_raw_reference_end_s=row.completion_confirmed_s-refend;
else,row.completion_entry_s=NaN;row.completion_confirmed_s=NaN;row.completion_delay_after_raw_reference_end_s=NaN;end
row.experimental_status='COMPLETED';
end

