from pathlib import Path
import importlib.util,json
base=Path(__file__).resolve().parent.parent
spec=importlib.util.spec_from_file_location('g0_verify',base/'tools/verify_derived_outputs.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
folder=base/'tests/summary_faults';folder.mkdir(exist_ok=True)
rows=[]
def rejects(name,data,missing=False):
    path=folder/(name+'.json')
    if not missing:path.write_text(data,encoding='utf-8')
    good=False
    try:module.check_summary(path,176)
    except (FileNotFoundError,json.JSONDecodeError,AssertionError):good=True
    rows.append(dict(name=name,passed=good))
rejects('missing_summary','',True)
rejects('torn_summary','{"status":"COMPLETED","new_trajectories":')
rejects('wrong_trajectory_count',json.dumps(dict(status='COMPLETED',new_trajectories=175,task_failures=[])))
rejects('hidden_task_failure',json.dumps(dict(status='COMPLETED',new_trajectories=176,task_failures=['failed_task'])))
file=folder/'complete.json';file.write_text(json.dumps(dict(status='COMPLETED',new_trajectories=176,task_failures=[])),encoding='utf-8');module.check_summary(file,176);rows.append(dict(name='complete_summary_accepted',passed=True))
report=dict(checks=len(rows),passed=sum(x['passed'] for x in rows),details=rows)
(base/'evidence/summary_integrity_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(report);assert all(x['passed'] for x in rows)
