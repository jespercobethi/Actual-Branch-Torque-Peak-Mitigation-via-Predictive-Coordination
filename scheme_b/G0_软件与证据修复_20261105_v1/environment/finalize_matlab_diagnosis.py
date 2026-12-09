from pathlib import Path
import json,hashlib
base=Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
v2=load(base/'matlab_exit_case_receipts_v2.json')
v4=load(base/'natural_exit_validation.json')
prefix=[r for r in v4 if r['tag'] in ['v4_prefix_1','v4_prefix_2','v4_prefix_3']]
failure=next(r for r in v4 if r['tag']=='v4_prefix_failure')
assert len(prefix)==3 and all(r['exit_code']==0 and not r['settings_error'] and r['body_receipt'] for r in prefix)
assert failure['exit_code']==1 and not failure['settings_error']
assert all(r['exit_code']==0 and r['settings_error'] and r['receipt_exists'] for r in v2)
rejected=[]
for file in ['settings_init_validation.json','natural_exit_validation.json']:
 for r in load(base/file):
  if r['exit_code']==-1073741819:rejected.append({'source':file,**r})
report={'issue':'B06','status':'WORK_SIDE_WORKAROUND_VERIFIED','date':'2026-11-06',
 'cause_evidence':'Matches MathWorks R2021b known headless exit issue: preferences system initialization required; local A/B confirms settings initialization eliminates the Settings exit error.',
 'vendor_source':'https://www.mathworks.com/matlabcentral/answers/1566246-got-error-using-exit-in-nodesktop-mode',
 'verified_launch_prefix':'g0_runtime_settings=settings;','exit_route':'natural -batch return; no explicit exit/quit and no warning suppression',
 'success_repetitions':3,'deliberate_failure_exit_code':1,'settings_error_after_prefix':False,
 'user_preferences_modified':False,'installation_modified':False,'isolated_preference_path':'E:/B_g0_matlab_exit_20261105_v2/prefs',
 'uninitialized_control':v2,'verified_cases':prefix,'verified_failure':failure,
 'rejected_native_exit_cases':rejected,'experimental_function_entry_shipped':False,
 'boundary':'This is an application-side compatibility fix, not a patch to MathWorks installation. Bare R2021b automatic exit remains reproducibly affected. Native exit failures seen in rejected wrapper/explicit-exit variants are retained and not declared fixed.'}
(base/'matlab_exit_status.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['issue','status','success_repetitions','deliberate_failure_exit_code','settings_error_after_prefix','user_preferences_modified','installation_modified']},ensure_ascii=False))
