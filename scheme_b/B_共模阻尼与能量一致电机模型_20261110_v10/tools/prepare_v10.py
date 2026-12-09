from common import *
import shutil
WORK.mkdir(exist_ok=False)
for name in ['src','native','runtime','csim','config','tests','reports','evidence','logs','thermal','em']:(ROOT/name).mkdir(exist_ok=True)
for name in ['build','pilot','extension','merged','em']:(WORK/name).mkdir()
for name in ['native','runtime','csim']:
 for p in (PARENT/name).iterdir():
  if p.is_file() and p.suffix in ['.c','.h']:shutil.copy2(p,ROOT/name/p.name)
for name in ['run_python.ps1','run_matlab.ps1']:shutil.copy2(PARENT/'tools'/name,ROOT/'tools'/name)
for name in ['frozen_algorithm.json','monitor_config.json','outer_interval_coefficients.mat','calibrated_interval.json','handoff_layout.json']:shutil.copy2(PARENT/'config'/name,ROOT/'config'/name)
protocol=dict(status='V10_DECLARED_BEFORE_NEW_RESULTS',utc=utc(),authorization='User renewed continue optimizing after the closed finiteV6-V9 stages',parents_readonly=True,
 control=dict(method='Common torsional velocity feedback before original shaped-total clipping; original common impulse-account/capacity/slew still enforced, optionally followed by previously fixed share-protected minimax',
  relative_velocity='vr-beta_dot; vr is nominal rotor-inertia weighted output-side motor speed',
  damping_request='-2*zeta_add*wn*Jm*(vr-beta_dot), scaled by original activation; wn=sqrt(sum(k)*(1/Jm+1/Jbeta))',
  added_damping_ratios=[.03,.06,.12],gates=['all_active','only_estimated_torque_excess_above_blade_load'],
  downstream_allocations=['original','fixed_v7_share_e05_g75'],maximum_pilot_changed_trajectories=72,maximum_observed_extension_changed_trajectories=1152,
  pilot_cases=['S001','S005','S009','S013','V039','V067'],zero_gain_case='S001',
  original_PI_currents_voltages_caps_slew_raw_reference_noise_and_physics_unchanged=True,
  no_new_online_information=True,nominal_damping_not_claimed_as_nonlinear_stability_theorem=True,
  screening='Original per-task gates on all six. Only eligible policies enter original observedS16/V80. Both full original primary and stress gates required before new calibration/holdouts',
  completion_time='Recompute from raw data and report relative to both window_cost and retained actor. Supplemental mean-time improvement target is separate, not a retroactive original gate',
  independent_seed_bases_locked=dict(calibration=3396100,primary80=3396200,stress16=3396300),new_interval80_not_used_to_tune_control=True),
 production=dict(method='Add frozen calibrated intervals and explicit domain-status fields to C backend, retain original wide hull and actor',gamma_unchanged=True,
  acceptance='96physical trajectory equivalence; all80previous interval cases numeric endpoint/domain equivalence; two full MATLAB production sessions; paired timing includes new products and every first period',
  new_statistical_units_from_software_replay=0,old_MATLAB_native_heap_and_cold_init_not_reclassified=True),
 magnetic=dict(method='Flux equals gradient of a fitted coenergy potential; degree3 then4, use PSD Bernstein coefficient matrices to certify positive incremental inductance over the declared box',
  fit_data='Frozen17Maxwell dq samples',current_scale_A=80,domain_id_A=[-40,40],domain_iq_A=[0,82],
  polynomial_degrees=[3,4],incremental_eigenvalue_lower_bound_H=1e-6,
  development_max_flux_vector_relative_error=.03,development_RMS_flux_vector_relative_error=.01,
  selection='Lowest degree satisfying flux fidelity and PD coefficient criterion. No model refit after new Maxwell outcomes',
  independent_Maxwell_dq_points_A=[[-20,20],[-20,60],[20,20],[20,60]],
  validation_max_flux_vector_relative_error=.03,torque_consistency_relative_limit=.05,torque_absolute_floor_Nm=.5,
  one_project_per_point_and_native_reopen_required=True,source_geometry_materials_angle_and_current_frame_fixed=True,
  q_above80_samples_are_map_identification_only_not_an80A_control_resource_gain=True,full_rotor_angle_temperature_demagnetization_or_real_rating_not_closed=True),
 thermal=dict(method='Find continuous Pareto cooling requirements with nonlinear copper-temperature feedback, retaining nine original uncertainty combinations',
  copper_fills=[.5,.6],winding_stator_W_K_range=[18,36],housing_ambient_W_K_range=[12,24],
  internal_design_worst_temperature_target_C=115,original_assumed_limit_C=120,
  cost_proxy='Gw/18+Ga/12, compare separately for each copper fill; proxy is not an identified price or physical installation cost',
  require_independent_graph_Radau_energy_and_nine_combination_checks=True,actual_material_cooling_duty_temperature_limits_unidentified=True))
write(ROOT/'config/v10_protocol.json',protocol)
write(ROOT/'evidence/parent_hashes.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in [PARENT/'OPTIMIZATION_STATUS_v6.json',PARENT/'交付校验_v6_20261110.json',PARENT/'reports/control_table_audit_and_performance.json',OLD/'em/dq_map_receipt.json']]))
print('V10_PREPARED',flush=True)
