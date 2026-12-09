from v37_validation_common import *
verify_policy();accept=read(P36/'acceptance_decision.json');pipeline=read(P36/'pipeline_equivalence.json');timing=read(P36/'serial_timing.json')
assert accept['trajectory_joint_pass'] and accept['narrow_uncovered_nodes']==0 and accept['outer_uncovered_nodes']==0
assert pipeline['all_physics_actions_and_new_diagnostics_pass'] and pipeline['narrow_uncovered_selected_nodes']==0 and pipeline['outer_uncovered_selected_nodes']==0
assert timing['full_finite_PC_cyclic_gate_pass'] and timing['samples']==72000 and timing['outliers_removed']==0
receipts=[]
for tag in ['v37_export_calibration','v37_calibration','v37_export_acceptance','v37_acceptance','v37_verify_pipeline',
            'v37_mex_session1','v37_mex_session2','v37_full_session1','v37_full_session2','v37_formal_timing']:
 p=ROOT/'evidence'/f'{tag}_process.json';q=read(p);assert q['actual_exit_code']==0
 receipts.append(dict(tag=tag,path=str(p),sha256=sha(p),actual_exit_code=0))
for source in ['frozen_policy.json','pipeline_frozen.json','validation_evaluator_frozen.json','matlab_sources_frozen.json']:
 record=read(E36/source)
 for row in record.get('source_files',record.get('files',[])):assert sha(row['path'])==row['sha256'],row['path']
rows=csv_rows(P36/'acceptance_metrics.csv');cohorts=[]
for group in ['primary','stress']:
 data=[r for r in rows if r['cohort']==group];decision=evaluate(data,POLICY)
 assert decision['development_or_validation_performance_pass']
 stored=next(q['decision'] for q in accept['decisions'] if q['cohort']==group)
 assert decision==stored
 base={r['case_id']:r for r in data if r['variant']=='window_cost'};candidate=[r for r in data if r['variant']==POLICY]
 avg=lambda variant,key:float(np.mean([float(r[key]) for r in data if r['variant']==variant]))
 complete=lambda variant,key:sum(int(float(r[key])) for r in data if r['variant']==variant)
 def observed(variant,timekey):
  values=[float(r[timekey]) for r in data if r['variant']==variant and r.get(timekey) not in [None,'','nan','None']]
  return float(np.mean(values)) if values else None
 rmse0=avg('window_cost','angle_rmse_deg');rmse1=avg(POLICY,'angle_rmse_deg')
 cohorts.append(dict(cohort=group,tasks=len(candidate),heavy_tasks=decision['heavy_tasks'],
    heavy_mean_peak_baseline_Nm=avg('window_cost','tau_peak_Nm') if decision['heavy_tasks']==len(candidate) else float(np.mean([float(base[r['case_id']]['tau_peak_Nm']) for r in candidate if int(float(r['scenario_class']))==3])),
    heavy_mean_peak_candidate_Nm=float(np.mean([float(r['tau_peak_Nm']) for r in candidate if int(float(r['scenario_class']))==3])),
    heavy_peak_reduction_percent=decision['heavy_mean_peak_reduction_percent'],
    all_mean_peak_baseline_Nm=avg('window_cost','tau_peak_Nm'),all_mean_peak_candidate_Nm=avg(POLICY,'tau_peak_Nm'),
    mean_raw_RMSE_baseline_deg=rmse0,mean_raw_RMSE_candidate_deg=rmse1,mean_RMSE_change_percent=100*(rmse1/rmse0-1),
    completion_baseline=complete('window_cost','completion_observed'),completion_candidate=complete(POLICY,'completion_observed'),
    tail_settled_baseline=complete('window_cost','tail_settled_observed'),tail_settled_candidate=complete(POLICY,'tail_settled_observed'),
    mean_first_completion_baseline_s=observed('window_cost','completion_confirmed_s'),mean_first_completion_candidate_s=observed(POLICY,'completion_confirmed_s'),
    mean_tail_completion_baseline_s=observed('window_cost','tail_settled_confirmed_s'),mean_tail_completion_candidate_s=observed(POLICY,'tail_settled_confirmed_s'),
    reverse_speed_worst_worsening_deg_s=decision['worst']['reverse_speed_worsening_deg_s'],all_original_and_additional_gates_pass=True))
certificate=dict(utc=utc(),status='G1_PASSED_SIMULATION_ACCEPTANCE_READY_FOR_MAIN_PROMOTION',
    G1_all_gates_pass=True,controller_adopted=False,policy=POLICY,new_calibration_tasks=24,new_independent_primary_tasks=80,new_independent_stress_tasks=16,
    new_seed_bases=VALIDATION['seed_bases'],independent_attempt_number=4,prior_failed_independent_attempts_preserved=True,
    original_reference_physical_resources_currentPI_and_information_contract_unchanged=True,
    original_evaluator_sha256=sha(OLD/'tools/evaluate_gates.py'),actor_or_gate_tuning_after_freeze=False,
    observed192_development_pass=read(P36/'risk_full_development.json')['all_groups_pass'],cohorts=cohorts,
    selected_held_nodes=accept['selected_nodes'],outer_uncovered_nodes=0,narrow_uncovered_nodes=0,
    narrow_maximum_width_ratio_to_outer=max(q['narrow_maximum_width_ratio'] for q in accept['coverage']),
    narrow_mean_width_ratio_to_outer=float(np.mean([q['narrow_mean_width_ratio'] for q in accept['coverage']])),
    confirmed_domain_exit_periods=pipeline['confirmed_outside_periods'],unknown_periods=pipeline['unknown_periods'],
    empirical_interval_not_global_physical_or_probability_guarantee=True,
    software=dict(full_pipeline96=True,two_MATLAB_full96_sessions=True,MEX_frames=36000,all_native_exit_codes_zero=True,
                  serial_samples=72000,serial_p99_ms=timing['p99_ms'],serial_maximum_ms=timing['maximum_ms'],serial_gate_pass=True,
                  all_first_periods_included=True,outliers_removed=0,best_run_selection=False,hardware_WCET=False),
    receipts=receipts,work=str(W36),reports=str(P36),frozen_policy_sha256=sha(E36/'frozen_policy.json'),
    native_pipeline_sha256=read(E36/'pipeline_frozen.json')['sha256'],
    conditional_80A_200rpm_200V_design_pass_unchanged=True,real_motor_rating_pass=False,joint_real_machine_validation_pass=False,
    original_G1_old_raw_retired_by_user=1255,no_old_N200_rerun=True,C_project_writes=False,
    retained_dense_software_duplicates=False,source='Frozen paired raw trajectories and independent source/readback validation')
write(P36/'G1验收证书_20261112_v37.json',certificate)
progress('G1_CONTROL_AND_SOFTWARE_ACCEPTED',G1_all_gates_pass=True,main_promotion_pending=True,
         primary_heavy_reduction_pct=cohorts[0]['heavy_peak_reduction_percent'],stress_heavy_reduction_pct=cohorts[1]['heavy_peak_reduction_percent'])
