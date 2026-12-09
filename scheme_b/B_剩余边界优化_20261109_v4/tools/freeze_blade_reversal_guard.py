from pathlib import Path
import hashlib,json,datetime
root=Path(__file__).resolve().parents[1]
target=root/'evidence/blade_reversal_guard_frozen.json';assert not target.exists()
items=['config/blade_reversal_guard_development.json','config/observer_60.json','native/blade_reversal_guard_mex.c','native/bin/blade_reversal_guard_mex.mexw64','tools/blade_reversal_guard_entry.m','tools/audit_blade_reversal_guard.py']
items.extend(str(p.relative_to(root)) for p in (root/'src/+gbrake').glob('*.m'))
for f in json.loads((root/'evidence/noclr_source_freeze.json').read_text(encoding='utf-8'))['files']:
    assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256']
files=[dict(path=f,sha256=hashlib.sha256((root/f).read_bytes()).hexdigest()) for f in items]
target.write_text(json.dumps(dict(status='FROZEN_BEFORE_GUARD_PILOT',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=files,shared_source_manifest='evidence/noclr_source_freeze.json',post_outcome_changes_allowed=False),indent=2),encoding='utf-8')
print('Frozen',len(files),'guard-specific files, verified244 shared files')
