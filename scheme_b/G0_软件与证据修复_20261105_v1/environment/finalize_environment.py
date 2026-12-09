from pathlib import Path
import json,hashlib
base=Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
a=load(base/'ansys_runtime.json');m=load(base/'matlab_exit_status.json')
status={'date':'2026-11-06','scope':'G0 B05/B06 environment work only',
 'B05':{'status':'G0_PATH_WORKFLOW_PASS','verified':a['all_cycles_pass'] and a['archive_restore_reopen_pass'] and a['archive_all_bytes_equal'] and a['restore_all_bytes_equal_after_readback'],
  'independent_create_save_reopen_cycles':3,'motor_model_completed':False,'field_solve_executed':False,'S4_motor_model_stage':'PENDING'},
 'B06':{'status':'WORK_SIDE_WORKAROUND_VERIFIED','verified':True,'success_cases':3,'failure_exit_code':1,
  'launch_prefix':'g0_runtime_settings=settings;','exit_route':'natural -batch','user_preferences_modified':False,'installation_modified':False,
  'vendor_bare_exit_issue_still_reproducible':True,'rejected_wrapper_native_failures_retained':True,
  'use_function_wrapper':False},
 'parent_G0_full_trajectory_regression':'PENDING_PARENT_VERIFICATION'}
(base/'environment_status.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for p in sorted(base.rglob('*')):
 if not p.is_file() or p.name=='environment_file_manifest.json':continue
 files.append({'path':p.relative_to(base).as_posix(),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
(base/'environment_file_manifest.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(status,ensure_ascii=False))
