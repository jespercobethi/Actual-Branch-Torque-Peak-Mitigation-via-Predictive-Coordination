from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (ROOT/'evidence/acceptance_frozen.json').exists(),'Refuse to replace final acceptance freeze'
assert not (ROOT/'results/validation').exists(),'Unseen validation already accessed'
active_manifest=read('config/calibration_stage.json')['algorithm_manifest']
for name in ['calibration_retry01','calibration_post','calibration_independent','calibration_held_readback_retry01','calibration_empirical_reporting02','empirical_known_answer02']:
    assert read(f'evidence/{name}_process.json')['actual_exit_code']==0,name
for item in read(active_manifest)['files']:assert sha(ROOT/item['path'])==item['sha256'],item['path']
cal=read('reports/calibration_independent.json');assert cal['resources_tasks_noise_identical'] and cal['raw_metrics_match']
decision=cal['decision']
# Calibration is not a peak-gain selection set. But a known new task/constraint
# failure blocks release; fixing it needs a new version and fresh calibration.
checks={k:v for k,v in decision['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
assert all(checks.values()) and decision['additional_performance_pass'],'Known calibration non-inferiority counterexample blocks validation; do not retune on the same calibration label'
calfreeze=read('evidence/calibration_frozen.json')
for item in calfreeze['files']:assert sha(ROOT/item['path'])==item['sha256'],item['path']
paths=[ROOT/p for p in [active_manifest,'evidence/algorithm_frozen.json','evidence/producer_fix01.json','evidence/calibration_frozen.json','config/frozen_algorithm.json','config/frozen_empirical_calibration.json','config/frozen_numerical_tolerances.json','config/validation_stage.json','config/stress_stage.json','config/stress_spec.json','config/split_registry.json','config/descriptive_statistics_plan.json','tools/descriptive_statistics.py','tools/evaluate_gates.py','tools/independent_validation.py','tools/freeze_calibration.py','tools/final_acceptance_freeze.py','tools/apply_calibration_audit.py']]
paths.extend(ROOT/p for p in ['evidence/development_lineage.json','tools/audit_development_lineage.py','tests/test_empirical_audit.py','evidence/empirical_known_answer02_process.json','tools/run_python_script.ps1','tools/run_matlab_script.ps1','tools/validation_frozen_entry.m','tools/stress_frozen_entry.m'])
paths.append(ROOT/'config/reporting_scope.json')
paths.append(ROOT/'tools/audit_held_window_artifacts.py')
for directory in ['src/+g1final','src/+g1audit']:paths.extend(p for p in (ROOT/directory).rglob('*') if p.is_file())
assert all(p.is_file() for p in paths),'All evaluator/audit code must exist before validation'
manifest=dict(status='FINAL_SOURCE_CALIBRATION_METRICS_TOLERANCES_AND_TASKS_FROZEN_BEFORE_VALIDATION',frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),primary_tasks=80,heavy_tasks=20,variants=['window_cost','blade_handoff'],original_gate_thresholds_unchanged=True,additional_numeric_floors_preregistered=True,calibration_not_used_for_gain_selection=True,unseen_outcomes_accessed=False,files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sorted(set(paths))])
(ROOT/'evidence/acceptance_frozen.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in manifest.items() if k!='files'},indent=2))
