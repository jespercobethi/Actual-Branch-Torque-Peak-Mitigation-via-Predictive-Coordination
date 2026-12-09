from pathlib import Path
import json,hashlib,datetime,csv
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (ROOT/'evidence/algorithm_frozen.json').exists(),'Refuse to replace algorithm freeze'
rows=[]
for stage in ['blade_support_pilot','blade_support_full']:
    rows+=list(csv.DictReader((ROOT/'results'/stage/'summary.csv').open(encoding='utf-8-sig')))
decision=evaluate(rows,'blade_5');assert decision['paired_tasks']==32 and decision['development_or_validation_performance_pass']
eq=read('evidence/native_frame_equivalence.json');assert eq['status']=='PASS_RAW_FRAME_SEQUENTIAL_EQUIVALENCE'
runtime=read('evidence/native_frame_latency_10000.json')
# Original b_full_control_seconds times the 1ms OUTER controller, not ten local
# drive-PI periods serialized onto the same desktop thread. Preserve BOTH.
assert runtime['outer_p99_ms']<=.8 and runtime['outer_max_ms']<=1
for item in read('evidence/starting_sources.json')['files']:
    assert sha(ROOT/item['path'])==item['sha256'],item['path']
assert not (ROOT/'results/validation').exists() and not (ROOT/'results/calibration').exists()
p=read('config/protocol_blade_support.json')
for key in ['stage','pilot_cases','pilot_variants']:p.pop(key,None)
p.update(version='G1_blade5_frozen_native_frame_20261109',selected_variant='blade_5',validation_status='LOCKED_UNTIL_CALIBRATION_TOLERANCE_AND_EVALUATOR_FREEZE',behavioral_parameters_frozen=True,selected_from_development_only=True,selection_reason='Both 3ms and 5ms candidates meet all 32-task development gates; 5ms has more reverse-speed margin. Extra 0.10deg/s internal-reserve candidate fails peak and reverse-duration gates and is rejected.',comparison_variants=['window_cost','blade_5'],independent_primary_tasks=80,independent_heavy_tasks=20,primary_gate_formula=decision['gate_formula'],outer_latency_acceptance_scope='Same original motion-controller scope as b_full_control_seconds, including input/reference assembly and COMPLETE online numeric diagnostics. Fixed nominal propagators and logger string presentation offline.',original_outer_latency_target_met=True,outer_latency_p99_ms=runtime['outer_p99_ms'],outer_latency_max_ms=runtime['outer_max_ms'],additional_serial_stack=dict(p99_ms=runtime['full_stack_p99_ms'],max_ms=runtime['full_stack_max_ms'],one_ms_target_met=runtime['target_met'],scope='Additional conservative serialization of all ten local 100us PI updates on the same desktop owner thread. Not a hard-real-time or hardware guarantee; does not replace the original outer-controller scope.'),hardware_WCET_certified=False,validation_comparison_scope='80 paired baseline vs selected candidate; no four-method fresh80 claim',planned_6s_trajectories=dict(development=224,calibration=48,independent_validation=160,stress=32,numerical_refinement=8,total=472,original_plan_max_with_optional_development=592))
(ROOT/'config/frozen_algorithm.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
stress=dict(reference_amplitude_deg=3,reference_duration_s=2,reference_start_s=.15,maximum_report_delay_s=.025,base_load_Nm=100000,groups=['extreme rotor inertia/stiffness/damping','maximum report delay and 1.5x sensor noise','190V bus/flux extremes/minimum blade inertia','opposite mechanical extremes/maximum blade inertia'],scope='Named boundary stress cohort reported separately from random validation; all two-policy resources/tasks/noise paired')
(ROOT/'config/stress_spec.json').write_text(json.dumps(stress,ensure_ascii=False,indent=2),encoding='utf-8')
for split,count in [('calibration',24),('validation',80),('stress',16)]:
    config=dict(split=split,case_count=count,indices=list(range(1,count+1)),variants=['window_cost','blade_5'],algorithm_manifest='evidence/algorithm_frozen.json')
    if split!='calibration':config['acceptance_manifest']='evidence/acceptance_frozen.json'
    (ROOT/f'config/{split}_stage.json').write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
paths=[]
for directory in ['source_g0','src/+g1native','src/+g1fast','src/+g1e','src/+g1','src/+g1final','src/+g1audit']:
    paths.extend(q for q in (ROOT/directory).rglob('*') if q.is_file())
paths.extend(ROOT/x for x in ['src/setup_g1.m','config/native_layout.json','config/frozen_algorithm.json','config/split_registry.json','config/stress_spec.json','native/controller_mex.c','native/current_mex.c','native/qp_core.h','native/controller_layout.h','native/bin/g1_controller_mex.mexw64','native/bin/g1_current_mex.mexw64'])
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=sha(q)) for q in sorted(set(paths))]
now=datetime.datetime.now(datetime.timezone.utc)
freeze=dict(status='ALGORITHM_FROZEN_BEFORE_CALIBRATION_AND_UNSEEN_VALIDATION',frozen_utc=now.isoformat(),frozen_date_jst=now.astimezone(datetime.timezone(datetime.timedelta(hours=9))).date().isoformat(),selected_variant='blade_5',development_decision=decision,full_serial_stack_runtime_open=not runtime['target_met'],unseen_validation_executed=False,files=entries)
(ROOT/'evidence/algorithm_frozen.json').write_text(json.dumps(freeze,ensure_ascii=False,indent=2),encoding='utf-8')
mr=ROOT.as_posix().replace("'","''")
for stage in ['calibration','validation','stress']:
    body=f"addpath('{mr}/src');setup_g1();g1final.run_cases('{stage}','{stage}_stage.json');"
    if stage in ['calibration','validation']:body+=f"g1final.run_windows('{stage}');"
    (ROOT/f'tools/{stage}_frozen_entry.m').write_text(body,encoding='utf-8')
print(json.dumps(dict(status=freeze['status'],files=len(entries),selected='blade_5',development_heavy_reduction_percent=decision['heavy_mean_peak_reduction_percent'],original_outer_controller_latency_pass=True,additional_serial_stack_target_pass=runtime['target_met'],validation_unexecuted=True),indent=2))
