from pathlib import Path
import json,hashlib,csv,datetime
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (ROOT/'evidence/algorithm_frozen.json').exists(),'Refuse to replace freeze'
assert not (ROOT/'results/calibration').exists() and not (ROOT/'results/validation').exists()
rows=[]
for name in ['development_reference','handoff_probe','handoff_full']:
    rows.extend(csv.DictReader((ROOT/'results'/name/'summary.csv').open(encoding='utf-8-sig')))
decision=evaluate(rows,'blade_handoff');assert decision['paired_tasks']==56 and decision['development_or_validation_performance_pass']
assert read('evidence/handoff_native_equivalence.json')['status']=='PASS_OBSERVER_HANDOFF_EQUIVALENCE'
runtime=read('evidence/handoff_latency_10000.json');assert runtime['outer_p99_ms']<=.8 and runtime['outer_max_ms']<=1
for item in read('evidence/starting_sources.json')['files']:assert sha(ROOT/item['path'])==item['sha256']
p=read('config/protocol_handoff.json')
p.update(version='G1_handoff_frozen_native_20261109',behavioral_parameters_frozen=True,selected_from_observed_development_only=True,observed_development_tasks=56,old_calibration_data_reused_as_calibration=False,new_calibration_tasks=24,independent_primary_tasks=80,independent_heavy_tasks=20,validation_status='LOCKED_UNTIL_FRESH_CALIBRATION_TOLERANCE_EVALUATOR_FREEZE',outer_latency_acceptance_scope='Original motion controller b_full_control_seconds scope plus input/reference assembly and complete numeric online diagnostics. Only logger string/legacy-struct presentation offline.',original_outer_latency_target_met=True,outer_latency_p99_ms=runtime['outer_p99_ms'],outer_latency_max_ms=runtime['outer_max_ms'],additional_serial_stack=dict(p99_ms=runtime['full_stack_p99_ms'],max_ms=runtime['full_stack_max_ms'],one_ms_target_met=runtime['target_met'],scope='Extra conservative same-thread serialization of all ten local current-PI updates; separately reported, not hardware WCET'),hardware_WCET_certified=False,primary_gate_formula=decision['gate_formula'],scope='Same frozen hypothetical M_f, original raw task/reference and resources; no physical motor identification, electromagnetic/thermal/rating validation.')
(ROOT/'config/frozen_algorithm.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
for split,count in [('calibration',24),('validation',80),('stress',16)]:
    config=dict(split=split,case_count=count,indices=list(range(1,count+1)),variants=['window_cost','blade_handoff'],algorithm_manifest='evidence/algorithm_frozen.json')
    if split!='calibration':config['acceptance_manifest']='evidence/acceptance_frozen.json'
    (ROOT/f'config/{split}_stage.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
paths=[]
for directory in ['source_g0','src/+g1switch','src/+g1e','src/+g1','src/+g1fast','src/+g1final','src/+g1audit']:
    paths.extend(q for q in (ROOT/directory).rglob('*') if q.is_file())
paths.extend(ROOT/x for x in ['src/setup_g1.m','config/handoff_layout.json','config/frozen_algorithm.json','config/split_registry.json','config/stress_spec.json','native/handoff_controller_mex.c','native/handoff_current_mex.c','native/handoff_layout.h','native/qp_core.h','native/bin/g1_handoff_controller_mex.mexw64','native/bin/g1_handoff_current_mex.mexw64'])
manifest=dict(status='ALGORITHM_FROZEN_BEFORE_FRESH_K24_AND_UNSEEN_V80',frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),selected_variant='blade_handoff',observed_development_decision=decision,old_v2_calibration_is_development_only=True,full_serial_stack_runtime_open=not runtime['target_met'],unseen_validation_executed=False,files=[dict(path=q.relative_to(ROOT).as_posix(),sha256=sha(q)) for q in sorted(set(paths))])
(ROOT/'evidence/algorithm_frozen.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
mr=ROOT.as_posix().replace("'","''")
for stage in ['calibration','validation','stress']:
    body=f"addpath('{mr}/src');setup_g1();g1final.run_cases('{stage}','{stage}_stage.json');"
    if stage in ['calibration','validation']:body+=f"g1final.run_windows('{stage}');"
    (ROOT/f'tools/{stage}_frozen_entry.m').write_text(body,encoding='utf-8')
print(json.dumps(dict(status=manifest['status'],files=len(manifest['files']),development_heavy_reduction_percent=decision['heavy_mean_peak_reduction_percent'],original_outer_latency_pass=True,additional_serial_stack_target_pass=runtime['target_met'],unseen_validation_tasks=80),indent=2))
