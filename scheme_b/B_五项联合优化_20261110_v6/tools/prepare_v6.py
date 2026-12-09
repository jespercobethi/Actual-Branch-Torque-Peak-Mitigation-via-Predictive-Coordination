from common import *
import shutil
WORK.mkdir(exist_ok=False)
for name in ['config','native','runtime','csim','src','tests','reports','evidence','logs','thermal','em']:(ROOT/name).mkdir(exist_ok=True)
for name in ['inputs_development','inputs_interval','outputs_development','outputs_interval','build','em']:(WORK/name).mkdir()
for name in ['native','runtime','csim']:
 for p in (OLD/name).iterdir():
  if p.is_file() and p.suffix in ['.c','.h']:shutil.copy2(p,ROOT/name/p.name)
for name in ['frozen_algorithm.json','monitor_config.json','outer_interval_coefficients.mat','handoff_layout.json']:
 shutil.copy2(OLD/'config'/name,ROOT/'config'/name)
protocol=dict(status='FIVE_TRACKS_DECLARED_BEFORE_V6_RESULTS',utc=utc(),authorization='User: continue optimizing these five',
 original_snapshots_readonly=True,new_controller_adopted=False,
 control=dict(method='Fixed-total constrained minimax of absolute predicted branch torque across all five nodes; polygon feasibility in two free inputs; capacity/slew and original outer common-mode/impulse resources retained',
  complementary_initialization_weights=[0,1],blend_gains=[.25,.5,1],trigger_nominal_peak_Nm=48000,
  bisection_iterations=22,pilot_cases=['S001','S005','S009','S013','V039','V067'],
  maximum_changed_pilot_trajectories=36,zero_gain_case='S001',independent_LP_tolerance_Nm=.1,
  extension='Only candidates passing every unchanged per-task gate on all six pilot cases may enter observed96; rank on formal stress-heavy reduction then original primary-heavy reduction; no further tuning',
  new_control_holdout_seeds_locked=dict(calibration=3396100,primary=3396200,stress=3396300),
  all_failed_candidates_and_actual_exit_codes_retained=True),
 software=dict(hypothesis='Prior observed crash stack includes libxml2/http/addons_registry background thread; this is a lead, not proven root cause',
  no_install_settings_license_or_firewall_changes=True,unsupported_nojvm_not_used=True,
  new_entry='One MATLAB session invokes external C per task then reads compact numeric signals; no MEX gateway in MATLAB process',
  acceptance='Two complete independent sessions, all C child exits0, all signals audited; no claim to fix original native MATLAB route from this alone'),
 timing=dict(method='Reuse actor prediction plus complementary correction instead of recomputing an identical 11-state propagation',
  source_equivalence_before_timing=True,all_first_periods_included=True,no_sample_filter=True,
  maximum_ms=1,p99_target_ms=.8,hardware_WCET=False,cold_MATLAB_initialization_not_reclassified=True),
 intervals=dict(calibration_cases='Previously observed W40/T16/R24/Q16,96 unique tasks',
  rule='Single gamma=1.02*maximum absolute normalized residual across every calibration task, branch, horizon and held-input window; fixed eta1 point predictor',
  no_claim_of_formal_conformal_coverage=True,independent_random_tasks=64,independent_stress_tasks=16,
  random_seed_base=3407100,stress_seed_base=3407200,node_tolerance_Nm=.02,
  acceptance='All80 tasks retained; zero node misses and mean full width below frozen expanded-legacy margin; no recalibration after new outcomes',
  control_policy='Original frozen blade_handoff, not a candidate optimized on new interval outcomes'),
 motor_thermal=dict(thermal='Search fixed grid of copper fill .5/.6, winding-stator conductance18/27/36WperK, housing-ambient12/18/24WperK; retain all27 cooling/loss scenarios, require continuous80A at40Cambient below120C under worst scenario',
  lexicographic_cost='Copper mass, then nominal ambient conductance, then winding-stator conductance; all costs disclosed',
  field='Copied magnetostatic project, actual80A, fixed geometry and currents, PM remanence multipliers1/.9/.85 as named hypotheses; verify actual binding, convergence and torque',
  real_material_temperature_demag_cooling_duty_limits_unidentified=True,real_rating_complete=False))
write(ROOT/'config/v6_protocol.json',protocol)
write(ROOT/'evidence/preparation_parent_snapshot.json',dict(utc=utc(),parents=[dict(path=str(p),sha256=sha(p)) for p in [OLD/'OPTIMIZATION_STATUS.json',OLD/'最终交付复核_20261110.json',OLD/'reports/original_frozen_evidence_preservation_final.json']]))
print('V6_PREPARED',flush=True)
