"""Register prospective G4 tasks/budgets/gates before any new control outcome."""
from g34_common import *
assert guard()
audit_path=R34/'g4_seed_registry_audit_v2.json'
audit=read(audit_path);assert audit['new_seed_registration_pass']
target=D34/'g4_experiment_protocol_root_v1.json';assert not target.exists()
registry=[]
for stage,count,base in [('development',32,3401100),('calibration',24,3402100),('validation',80,3403100),('stress',16,3404100)]:
    cases=[]
    for index in range(1,count+1):
        noise=base*1000+index;assert noise<2**32
        cases.append(dict(index=index,plant_seed=base+index,noise_seed=noise,original_class=(index-1)%4+1,
                          original_predeclared_heavy=((index-1)%4+1)==3))
    registry.append(dict(stage=stage,count=count,base=base,cases=cases))
source_plan=BASE/'B方案修复与验收计划_20261105_v1/02_验收目标与试验协议.json'
gates=read(source_plan)
protocol=dict(utc=utc(),status='FROZEN_BEFORE_NEW_G4_CONTROLLER_OUTCOMES',
    material_passport=dict(material_type='prospective conditional numerical protocol',permitted_use='G4 simulation only; not engineering rating'),
    reference_motor='Finite AH V20 reference from accepted G2',
    new_motor='Select only V18/V19/V21 under g4 independent FE periodic protocol; V20 is comparator, no guarantee of positive design gain',
    geometry_selection_uses_new_control_tasks=False,
    same_resource_contract=dict(gear_ratio=600,nominal_bus_V=200,original_bus_uncertainty_retained=True,
        phase_peak_current_command_A=80,physical_actual_current_hard_clamp=False,
        space='310mmODx180mmstack',same_steel_copper_PM_volume_mass=True,same_named_cooling=True,
        original_reference_load_capacity_report_and_noise_definition=True,original_task_duration_s=6.,physical_Ts_s=.0001,outer_Ts_s=.001),
    model_coverage=dict(Iq_must_include_reported_negative_resource=True,proposed_Id_A=[-2,2],proposed_Iq_A=[-82,82],
        rpm=[-500,500],temperature_C=[20,120],extrapolation='Explicit DOMAIN_FAILURE, no silent clipping',
        discrete_grid_and_holdout_pass_required=True,nominal_actual_and_realization_hashes_separate=True),
    magnetic_uncertainty='Use accepted deterministic nonlinear field maps; do not overwrite with old independently sampled Ld/Lq/psi scalars. Robustness to random manufactured magnetic maps remains unvalidated.',
    transferred_uncertainty='Original exogenous load/noise/report/capacity and documented same paired R/J/b/k/c/Jbeta/bbeta/bus ratios; motor-specific nominal geometry J/R stay correctly grouped',
    temperatures=dict(development_C=40.,calibration_C=40.,validation_C=40.,stress_C=100.,
        physical_scope='Fixed uniform temperature per task, Tw and Tpm separate interfaces; no claim of fully coupled time-varying thermal EM validation',
        controller_uses_only_predeclared_nominal_temperature_case=True,
        thermal_screen='6sON/54sREST source-envelope comparison with actual current/speed bounds and worst transferred R/b, after new field-loss sources available'),
    random_seeds=registry,seed_audit=str(audit_path),seed_audit_sha256=sha(audit_path),
    heavy_rule='Preserve original source class==3 predeclared membership: V20 and S4. Stress generator all16 have180000Nm segment; additionally disclose all16 actual-load stress results.',
    controllers=['K_ref_original_window','K_new_risk_s45_e1000_a10_family'],
    common_ports='Same full nominal Te inverse/capacity/current PI for both methods of a motor; no actual truth/future to outer()',
    tuning=dict(shared_development_tasks=32,equal_gain_trials_per_motor_controller=3,gain_scales=[.8,1.,1.2],
        PI='Same nominal-H/R bandwidth rule; parameters and cache hash grouped by motor',
        objective_order=['no original task/physics failures','no original tracking gate harm','lowest predefined heavy branch peak','lowest all-case RMSE'],
        rounds_max=2,second_round_requires_new_method_version_and_retained_first_failure=True,
        no_calibration_or_validation_used_to_select_gain=True),
    calibration=dict(count=24,scope='Only predeclared nominal predictor error-envelope formula; no performance-based choice using C',
                     per_motor_and_method_coverage=True,source_formula_and_inputs_hash_required=True),
    validation=dict(tasks=80,combinations=4,total_trajectories=320,
        all_four_share_identical_exogenous_task_and_paired_uncertainty=True,
        release_requires=['both models field/holdout/mesh/native reread passed','500rpm and signed current loss screen',
            'G3 conditional thermal screen for each motor','fully implemented actor and matching nominal-cache/hash',
            'D-only selection and C envelope frozen','source/config/model/seed manifest frozen'],
        not_generated_or_run_by_this_protocol=True),
    stress=dict(tasks=16,combinations=4,total_trajectories=64,not_mixed_with_random_population=True),
    performance_gates=dict(original=gates['existing_gate'],additional=gates['additional_proposed'],
        scope='Apply same-motor K_new vs K_ref; report motor main effect and interaction separately, including negative effects',
        zero_baseline='Retain original absolute tolerance logic; no zero-baseline percentage',
        field_map_gate_and_experiment_quality_are_separate_from_positive_performance=True),
    evidence=dict(formal_state_output='Retain full physical-step float64 states and applied/requested controls needed for independent metrics',
        development_output='Retain raw task, per-trial result/failed states and metric evidence; no silent rerun/overwrite',
        output_root=str(W34),no_C_project_or_temp=True,no_ZIP=True,
        finite_task_level_bootstrap_descriptive_only=True,all_failures_retained=True),
    hardware_or_real_thermal_certification=False,G4_release=False,G4_pass=False,
    source_acceptance_protocol=str(source_plan),source_acceptance_protocol_sha256=sha(source_plan),G1_G2_unchanged=guard())
write(target,protocol)
write(E34/'g4_new_seed_registration_root_v1.json',dict(utc=utc(),status='REGISTERED_NOT_GENERATED',groups=registry,
    audit=str(audit_path),audit_sha256=sha(audit_path),protocol=str(target),protocol_sha256=sha(target),formal_tasks_generated=False))
event('g4_root','PROSPECTIVE_SEEDS_BUDGETS_AND_GATES_FROZEN',protocol=str(target),formal_tasks_generated=False)
