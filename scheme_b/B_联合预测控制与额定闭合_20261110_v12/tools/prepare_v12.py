from common import *
import shutil
WORK.mkdir(exist_ok=False)
for name in ['src','native','runtime','csim','tests','config','reports','logs','evidence','em','thermal']:(ROOT/name).mkdir(exist_ok=True)
for name in ['build','pilot','extension','em','rating']:(WORK/name).mkdir()
for name in ['run_python.ps1','run_matlab.ps1']:shutil.copy2(V10/'tools'/name,ROOT/'tools'/name)
for name in ['native','runtime','csim']:
 for p in (V10/name).iterdir():
  if p.is_file() and p.suffix in ['.h','.c']:shutil.copy2(p,ROOT/name/p.name)
plan=dict(status='V12_BEFORE_ANY_NEW_POLICY_OR_RATING_OUTCOME',utc=utc(),authorization='User explicitly asks to finish control5percent and complete electromagnetic/thermal acceptance; prior conditional-model authorization remains active',
 control=dict(method='Five-variable convex two-move predictive shield around retained bounded-load-lead coordinator: first3U, future common increment, peak epigraph',
  first_future_move_s=.005,horizons_s=[.001,.005,.01,.02,.03],fusion_weight=1,
  candidate_speed_guard_deg_s=[.005,.01],candidate_share_growth=[.02,.05],position_guard_deg=.001,share_residual_floor_Nm=1,
  objective='normalized peak plus .005||u-u_baseline||^2+.001*d_future^2+.0000005*peak^2',
  original_current_PI_voltage_caps_slew_raw_task_and_executed_impulse_account_unchanged=True,
  future_inputs_use_current_reported_caps_only=True,future_reference='Current raw angle+current raw speed*h, not future profile samples',
  nominal_plan_credit='End credit no worse than baseline held plan; executed first-step ledger keeps original[0,J*maxrate]bounds',
  QP_max_iterations=200,primal_normalized_tolerance=2e-10,KKT_tolerance=1e-7,
  solver_failure='Hard numeric failure retained; never silently substitute a passed trajectory',
  prospective_controller_inputs=['current original measurements','current raw reference','received capacity','existing nominal model','controller history'],forbidden=['true branch torque','true plant parameters','future load/capacity schedules','offline baseline trajectory'],
  pilot_cases=['S001','S005','S009','S013','V039','V067'],maximum_changed_pilot=24,maximum_observed_extension=384,
  promotion='All original per-task nondegradation pilot gates, then original observedS16/V80 joint5percent+other gates, then policy-specific calibration and new independent paired80+16',
  original_metric_formula_and_tolerances_frozen=True,independent_seeds_locked=dict(calibration=3396100,primary80=3396200,stress16=3396300),
  policy_adoption_requires_new_independent_control_and_runtime_acceptance=True),
 electromagnetic=dict(next_step='Diagnose native winding/global magnetization coordinates and rotor-angle dependence; do not fit away prior3of4torque failures',
  first_gate='Copied source zero-angle80A reproduction before any angle scan',
  full_material_temperature_demag_curves_not_available=True,real_rating_cannot_be_asserted_from_hypotheses=True),
 thermal=dict(next_step='Assemble conditional80A/200rpm electromagnetic-loss/hot-resistance/thermal numerical operating envelope, retain115Cdesign and120Cassumedlimit distinctions',
  measured_cooling_duty_and_limits_not_available=True,conditional_numerical_acceptance_is_separate_from_real_machine_rating=True))
write(ROOT/'config/v12_protocol.json',plan)
write(ROOT/'evidence/parent_hashes.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in [V10/'OPTIMIZATION_STATUS_v10.json',V10/'交付校验_v10_20261110.json',V10/'reports/energy_capability_audit.json',V6/'config/calibrated_interval.json',OLD/'em/dq_map_receipt.json']]))
print('V12_PREPARED')
