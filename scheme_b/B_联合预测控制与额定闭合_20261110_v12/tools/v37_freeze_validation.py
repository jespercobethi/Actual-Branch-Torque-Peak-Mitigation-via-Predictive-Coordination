from v36_common import *
import importlib.util
dev=read(P36/'risk_full_development.json');assert dev['all_groups_pass']
assert not (E36/'frozen_policy.json').exists()
risk=read(E36/'risk_builds_and_source_freeze.json')
for q in risk['files']:assert sha(q['path'])==q['sha256']
build=dev['build'];assert sha(build['exe'])==build['sha256']
baseline=read(ROOT/'evidence/window_cost_build.json');assert sha(baseline['exe'])==baseline['sha256']
prior=set()
for row in read(G1/'config/split_registry.json')['rows']:
 for key in ['plant_seed','noise_seed']:
  if key in row:prior.add(int(row[key]))
for filename in ['frozen_selected_control_v17.json','frozen_selected_control_v25.json']:
 q=read(ROOT/'config'/filename)
 for group,base in q.get('new_control_seed_bases',q.get('new_seed_bases',{})).items():
  count=24 if group=='calibration' else 16 if group.startswith('stress') else 80
  prior.update(int(base)+i for i in range(1,count+1));prior.update(int(base)*1000+i for i in range(1,count+1))
for row in read(ROOT/'evidence/round_20261112_r1/seed_registry.json')['rows']:
 prior.update([int(row['plant_seed']),int(row['noise_seed'])])
new=[]
for group,base,count in [('calibration',3399100,24),('primary',3399200,80),('stress',3399300,16)]:
 for i in range(1,count+1):new.append(dict(stage=group,index=i,plant_seed=base+i,noise_seed=base*1000+i))
ids=[row[key] for row in new for key in ['plant_seed','noise_seed']]
assert len(ids)==len(set(ids)) and not set(ids)&prior and max(ids)<2**32
write(E36/'seed_registry.json',dict(utc=utc(),before_profile_generation=True,disjoint_from_registered_prior_seeds=True,rows=new,
                                 prior_registry_size=len(prior),old_failed_cohorts_remain_observed_development=True))
validation=dict(utc=utc(),before_new_calibration_or_validation=True,work=str(W36),reports=str(P36),evidence=str(E36),
 policy=build['name'],build=build,baseline=baseline,seed_bases=dict(calibration=3399100,primary=3399200,stress=3399300),
 counts=dict(calibration=24,primary=80,stress=16),fourth_independent_attempt_in_project_history=True,
 one_policy_for_this_cohort=True,no_actor_or_gate_retuning_from_independent_results=True,
 original_resources_reference_PI_contract_and_evaluate_gates_unchanged=True,
 diagnostic_calibration='Aggregate max absolute held-node residuals from previous observed round1 plus new K24; narrow radius=1.20*maxres+5Nm; outer margins=max(original,1.35*maxres+10Nm); all frozen before new80+16 generation',
 domain_calibration='Finite public-feature ranges from observed round1 and newK24, context-specific; 10% span+instrument floors; initial nonfinite consistency remains unknown',
 domain_floors=[.005,.005,.1,.1,.005,1.,.1,1.,.005,1.],
 narrow_is_empirical_not_global_physical_or_probability_guarantee=True,
 narrow_coverage_must_be_reported_for_all_nodes_and_by_domain=True,
 narrow_width_must_be_less_than_outer=True,
 matlab_two_full96_sessions=True,mex_two18000_sessions=True,
 duplicate_dense_software_replays_removed_after_SHA_and_full_equation_checks=True,
 software_raw_per_period_times_retained=True,
 serial_timing_cases=['V003','V007','V039','V067','S003','S011'],serial_trials_per_case=2,
 serial_p99_gate_ms=.8,serial_max_gate_ms=1.,all_first_periods_included=True,outliers_removed=0,
 timing_best_run_selection=False,hardware_WCET=False,
 preserved_output_budget_GiB=30,C_project_writes=False,default_main_not_changed_before_full_acceptance=True)
write(ROOT/'config/g1_v37_validation_protocol.json',validation)
source=(ROOT/'src/+bround20261112/export_inputs.m').read_text(encoding='utf-8')
source=source.replace('evidence/round_20261112_r1/frozen_policy.json',f'evidence/{R36}/frozen_policy.json')
source=source.replace("'shortdelay_s900'",repr(build['name']))
source=source.replace('evidence/round_20261112_r1/calibration_frozen.json',f'evidence/{R36}/calibration_frozen.json')
source=source.replace('3398100','3399100').replace('3398200','3399200').replace('3398300','3399300')
source=source.replace(str(OLDROUND/'inputs').replace('\\','/'),str(W36/'inputs').replace('\\','/'))
source=source.replace('round_20261112_r1_input_',R36+'_input_')
folder=ROOT/'src/+g1v37';folder.mkdir(exist_ok=False)
(folder/'export_inputs.m').write_text(source,encoding='utf-8')
for stage in ['calibration','acceptance']:
 text="b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));g1v37.export_inputs('"+stage+"');\n"
 (ROOT/'tools'/f'v37_export_{stage}_entry.m').write_text(text,encoding='utf-8')
paths=[D36/'native/v37_controller.c',D36/'runtime/controller_v37.c',D36/'csim/v37_simulator.c',
       *[D36/'native'/name for name in ['recovery_layout.h','handoff_layout.h','qp_core.h','minimax_peak.h','share_fraction.h','handoff_current_mex.c','monitor_mex.c']],
       D36/'runtime/mex.h',V10/'tools/control_metrics.py',OLD/'tools/evaluate_gates.py',
       folder/'export_inputs.m',ROOT/'config/g1_v37_validation_protocol.json',
       G1/'source_g0/dependency/week3_matlab/+bweek3/sample.m',G1/'src/+g1final/stress_case.m',G1/'config/stress_spec.json']
import independent_validation
paths.append(Path(independent_validation.__file__))
write(E36/'frozen_policy.json',dict(utc=utc(),status='POLICY_FROZEN_BEFORE_NEW_K24_AND_FOURTH_PRIMARY80_STRESS16',
      policy=build['name'],build=build,baseline=baseline,counts=validation['counts'],seed_bases=validation['seed_bases'],
      source_files=[dict(path=str(p),sha256=sha(p)) for p in paths],
      old192_development_pass=True,original_contract_and_gates_unchanged=True,no_independent_tuning_allowed=True))
write(E36/'passport.json',dict(schema='ARS Material Passport',workflow='experiment-agent run+validate',
       task='G1 control repair',unit='paired trajectory',parameter_status='Frozen simulation assumptions, not identified hardware',
       data_status='192 observed development tasks; new K24 and fourth80+16 generated only after policy freeze',
       source_freeze=str(E36/'frozen_policy.json'),historical_failures_preserved=True,C_project_writes=False))
progress('POLICY_FROZEN_FOR_FRESH_VALIDATION',policy=build['name'],new_calibration=24,new_primary=80,new_stress=16)
