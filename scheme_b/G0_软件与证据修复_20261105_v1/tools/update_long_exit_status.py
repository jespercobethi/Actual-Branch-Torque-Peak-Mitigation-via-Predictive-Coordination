from pathlib import Path
from datetime import datetime,timezone
import json

base=Path(__file__).resolve().parent.parent
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
if (base/'G0_ACCEPTANCE_DONE.json').exists():raise SystemExit('Overall acceptance marker exists; use its sealed evidence')
controller=read(base/'evidence/long_session_exit_gate_status.json')
run=Path(controller['run_root'])
stages=['observed_baselines','ablations','development','calibration','context_development','validation']
count=sum(len(list((run/'results'/s).glob('*_DONE.json'))) for s in stages)
window_count=sum(len(list((run/'results'/(s+'_windows')).glob('*_DONE.json'))) for s in ['calibration','validation'])
progress=read(run/'evidence/session_progress.json') if (run/'evidence/session_progress.json').exists() else {}
exits=read(run/'evidence/exit_process_receipts.json') if (run/'evidence/exit_process_receipts.json').exists() else []
if isinstance(exits,dict):exits=[exits]
state=read(base/'G0_PARTIAL_STATUS.json')
state.update(status='G0_DECLARED_LONG_SESSION_EXIT_VALIDATION_RUNNING' if controller['status']=='RUNNING' else controller['status'],
             full_G0_pass=False,date='2026-11-07',checked_utc=datetime.now(timezone.utc).isoformat(),
             prior_176_numerical_regression='PASSED_NUMERICAL_SUBGATE',full_176_physical_array_regression='PRIOR_NUMERICAL_SUBGATE_PASSED_CURRENT_INDEPENDENT_EXIT_RUN_IN_PROGRESS',
             diagnostic_9974_840_full_repair_verification='VERIFIED_IN_PRIOR_FULL_NUMERICAL_DATA_CURRENT_EXIT_RUN_PENDING',
             current_runner_schema='g0_long_session_exit_gate_v1',current_matlab_root='E:/matlab',current_matlab_version='9.11.0.1769968',
             current_entry_mode='single_long_batch_natural_exit',current_jvm_enabled=True,
             run_root=str(run),committed_trajectories=count,committed_window_audits=window_count,
             current_progress=progress,current_controller=controller,captured_exit_sessions=exits,
             required_exit_codes=[0,0,0,1],native_process_exit_gate_closed=False,
             next_step='Complete the frozen long-session exit protocol with independent arrays, readbacks and actual OS exit receipts')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(status=state['status'],trajectories=count,windows=window_count,phase=progress.get('phase'),captured_exits=[x.get('exit_code') for x in exits],full_G0_pass=False)))
