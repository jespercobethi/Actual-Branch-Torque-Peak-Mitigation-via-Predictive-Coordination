from pathlib import Path
import json,zipfile,hashlib
base=Path(__file__).resolve().parent.parent
state=json.loads((base/'G0_ACCEPTANCE_DONE.json').read_text(encoding='utf-8'))
assert state['status']=='G0_PASS'
target=base/'G0_软件修复源码与验收证据_20261107.zip'
if target.exists():raise RuntimeError('Refuse overwrite an existing delivery archive')
files=[]
for folder in ['work','reports','evidence','environment']:
    for p in sorted((base/folder).rglob('*')):
        if not p.is_file() or p.name.endswith('.lock') or p.suffix=='.tmp':continue
        if p.name=='prior_access_violation_background_addons_stack.txt':continue
        if p.name=='acceptance_owner.lock':continue
        files.append(p)
for folder in ['tools','tests']:
    files += [p for p in sorted((base/folder).iterdir()) if p.is_file() and p.suffix in ['.py','.ps1','.m']]
files += [p for p in base.iterdir() if p.is_file() and p.suffix in ['.md','.json']]
test_results=[base/'tools/test_runs/transactions/transaction_checks.json',base/'tools/test_runs/transactions/transaction_checks.csv',base/'tools/test_runs_v4/preflight_checks.json',base/'tools/test_runs/runtime_binding_20261107_v8/runtime_binding_checks.json',base/'tests/task_exception_propagation_20261107/task_exception_checks.json']
files+=test_results
files.append(base/'tools/test_runs/resume_provenance_20261107/resume_provenance_checks.json')
files += [p for p in (base/'tests/isolated_preferences_probe_20261106/evidence').iterdir() if p.is_file() and p.suffix=='.json']
files += [p for p in (base/'tests/guarded_interactive_exit_20261107/evidence').iterdir() if p.is_file() and p.suffix=='.json']
files += [p for p in (base/'diagnostics_20261107').iterdir() if p.is_file() and p.suffix in ['.py','.json','.csv','.txt'] and not p.name.endswith('.raw.txt')]
files += [p for p in (base/'official_update').glob('*.json') if p.is_file()]
files += [p for p in (base/'official_update').glob('*.md') if p.is_file()]
validation_pointer=json.loads((base/'official_update/current_runtime_validation.json').read_text(encoding='utf-8-sig'))
files += [p for p in Path(validation_pointer['directory']).iterdir() if p.is_file() and p.suffix in ['.json','.csv','.m']]
manifest=[dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(set(files))]
with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for item in manifest:z.write(base/item['path'],item['path'])
    z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as z:assert z.testzip() is None
receipt=dict(archive=target.name,bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),files=len(manifest),raw_176_trajectory_MAT_included=False,raw_location=str(Path(state['run_root'])/'results'))
(base/'交付包校验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=False))
