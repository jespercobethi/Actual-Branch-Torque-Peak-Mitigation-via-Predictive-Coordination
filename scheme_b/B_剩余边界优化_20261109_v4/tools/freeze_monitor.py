from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert not (ROOT/'results/fresh_monitor').exists() and not (ROOT/'evidence/monitor_frozen.json').exists()
eq=json.loads((ROOT/'evidence/monitor_equivalence.json').read_text(encoding='utf-8'));assert eq['exact_physical_arrays']==14
assert json.loads((ROOT/'evidence/monitor_check_process.json').read_text(encoding='utf-8-sig'))['actual_exit_code']==0
paths=[]
for folder in ['source_g0','src/+g1','src/+g1e','src/+g1fast','src/+g1switch','src/+g1audit','src/+g1final','src/+gmon']:
    paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
paths.extend(ROOT/p for p in ['src/setup_g1.m','config/monitor_config.json','config/frozen_algorithm.json','config/handoff_layout.json','config/stress_spec.json','native/monitor_mex.c','native/handoff_layout.h','native/bin/b4_monitor_mex.mexw64','native/bin/g1_handoff_controller_mex.mexw64','native/bin/g1_handoff_current_mex.mexw64','tools/study_monitor.py','tools/complete_monitor_config.py','tools/monitor_fresh_entry.m'])
manifest=dict(status='MONITOR_SOURCE_COEFFICIENTS_MARGINS_AND_FRESH_TASKS_FROZEN_BEFORE_NEW56',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sorted(set(paths))],
    controller_change=False,predictor_independent_tasks=56,old_V80_observed_for_new_monitor=True,
    old_G1_primary_control_pass_preserved=True,full_G1_new80_performance_claim=False)
(ROOT/'evidence/monitor_frozen.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print(manifest['status'])
