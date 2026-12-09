"""Original ratio-of-mean-peaks gate, plus separately named non-inferiority gates."""
import math,numpy as np
def number(r,key):return float(r[key])
def flag(r,key):return bool(int(float(r[key])))
def evaluate(rows,variant,tolerances=None):
    tolerances=tolerances or dict(excess_integral_Nms=0.,excess_duration_s=0.)
    base={r['case_id']:r for r in rows if r['variant']=='window_cost'}
    candidate=[r for r in rows if r['variant']==variant];assert candidate
    assert len({r['case_id'] for r in candidate})==len(candidate)
    assert all(r['case_id'] in base for r in candidate)
    heavy=[r for r in candidate if int(number(r,'scenario_class'))==3]
    mean=lambda rs,key:float(np.mean([number(r,key) for r in rs]))
    peak_reduction=100*(1-mean(heavy,'tau_peak_Nm')/mean([base[r['case_id']] for r in heavy],'tau_peak_Nm'))
    paired_reduction=float(np.mean([100*(1-number(r,'tau_peak_Nm')/number(base[r['case_id']],'tau_peak_Nm')) for r in heavy]))
    gates=dict(heavy_mean_peak_reduction_at_least_5=peak_reduction>=5,
      per_task_peak_harm_at_most_1=all(number(r,'tau_peak_Nm')<=1.01*number(base[r['case_id']],'tau_peak_Nm')+1e-8 for r in candidate),
      per_task_raw_RMSE_harm_at_most_5=all(number(r,'angle_rmse_deg')<=1.05*number(base[r['case_id']],'angle_rmse_deg')+1e-10 for r in candidate),
      no_new_legacy_failure=all(number(r,'legacy_software_failure')<=number(base[r['case_id']],'legacy_software_failure') for r in candidate),
      no_new_tail_completion_censoring=all(number(r,'tail_settled_observed')>=number(base[r['case_id']],'tail_settled_observed') for r in candidate),
      zero_numerical_failures=sum(number(r,'numeric_failure_steps')+number(r,'candidate_numeric_failures') for r in candidate)==0)
    primary=all(gates.values())
    additional=dict(all_mean_peak_not_increased=mean(candidate,'tau_peak_Nm')<=mean([base[r['case_id']] for r in candidate],'tau_peak_Nm')+1e-8,
      actual_current_peak_harm_at_most_1=all(number(r,'current_peak_A')<=1.01*number(base[r['case_id']],'current_peak_A')+1e-8 for r in candidate),
      capacity_share_RMS_harm_at_most_5=all(number(r,'capacity_share_rms_Nm')<=1.05*number(base[r['case_id']],'capacity_share_rms_Nm')+1e-8 for r in candidate),
      reverse_extra_duration_at_most_10ms=all(number(r,'reverse_duration_s')<=number(base[r['case_id']],'reverse_duration_s')+.01+1e-12 for r in candidate),
      reverse_speed_worsening_at_most_0p05_deg_s=all(number(r,'minimum_blade_speed_deg_s')>=number(base[r['case_id']],'minimum_blade_speed_deg_s')-.05-1e-12 for r in candidate),
      excess_integral_not_increased=all(number(r,'common_excess_integral_Nms')<=number(base[r['case_id']],'common_excess_integral_Nms')+tolerances['excess_integral_Nms'] for r in candidate),
      excess_any_duration_not_increased=all(number(r,'common_excess_any_branch_s')<=number(base[r['case_id']],'common_excess_any_branch_s')+tolerances['excess_duration_s'] for r in candidate),
      first_completion_not_lost=all(number(r,'completion_observed')>=number(base[r['case_id']],'completion_observed') for r in candidate))
    worst={}
    for key,label in [('tau_peak_Nm','peak_harm_pct'),('angle_rmse_deg','RMSE_harm_pct'),('current_peak_A','current_harm_pct'),('capacity_share_rms_Nm','share_harm_pct')]:
        values=[100*(number(r,key)/number(base[r['case_id']],key)-1) for r in candidate]
        index=int(np.argmax(values));worst[label]=values[index];worst[label+'_case']=candidate[index]['case_id']
    worst['reverse_extra_s']=max(number(r,'reverse_duration_s')-number(base[r['case_id']],'reverse_duration_s') for r in candidate)
    worst['reverse_speed_worsening_deg_s']=max(number(base[r['case_id']],'minimum_blade_speed_deg_s')-number(r,'minimum_blade_speed_deg_s') for r in candidate)
    failures=[dict(case=r['case_id'],new_failure=flag(r,'failure') and not flag(base[r['case_id']],'failure'),peak_ratio=number(r,'tau_peak_Nm')/number(base[r['case_id']],'tau_peak_Nm'),raw_RMSE_ratio=number(r,'angle_rmse_deg')/number(base[r['case_id']],'angle_rmse_deg'),share_RMS_ratio=number(r,'capacity_share_rms_Nm')/number(base[r['case_id']],'capacity_share_rms_Nm'),reverse_extra_s=number(r,'reverse_duration_s')-number(base[r['case_id']],'reverse_duration_s')) for r in candidate]
    return dict(variant=variant,paired_tasks=len(candidate),heavy_tasks=len(heavy),heavy_mean_peak_reduction_percent=peak_reduction,heavy_mean_of_paired_reductions_descriptive_percent=paired_reduction,gate_formula='100*(1-mean(candidate heavy peak)/mean(paired baseline heavy peak)), same as frozen build_week4_summary.py',primary_existing_gates=gates,primary_existing_gate_pass=primary,additional_performance_gates=additional,additional_performance_pass=all(additional.values()),development_or_validation_performance_pass=primary and all(additional.values()),worst=worst,mean_baseline_peak_Nm=mean([base[r['case_id']] for r in candidate],'tau_peak_Nm'),mean_candidate_peak_Nm=mean(candidate,'tau_peak_Nm'),baseline_completion_count=sum(flag(base[r['case_id']],'completion_observed') for r in candidate),candidate_completion_count=sum(flag(r,'completion_observed') for r in candidate),baseline_tail_settled_count=sum(flag(base[r['case_id']],'tail_settled_observed') for r in candidate),candidate_tail_settled_count=sum(flag(r,'tail_settled_observed') for r in candidate),case_details=failures)
