from pathlib import Path
import hashlib,json,datetime,shutil
root=Path(__file__).resolve().parent
assert (root/'config/context_calibration.json').exists()
dest=root/'evidence/frozen_execution_sources';assert not dest.exists()
items=[]
for folder in ('matlab','config','vendor','dependency'):
 for p in sorted((root/folder).rglob('*')):
  if not p.is_file():continue
  rel=p.relative_to(root);q=dest/rel;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
  items.append(dict(path=rel.as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
cal=[]
for p in sorted((root/'results/calibration').glob('*__*.mat')):
 cal.append(dict(path=p.relative_to(root).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
assert len(cal)==8
report=dict(status='FROZEN_BEFORE_CONTEXT_DEVELOPMENT_AND_NEW_VALIDATION',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=items,calibration_sources=cal)
(root/'evidence/frozen_execution_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print('FROZEN',len(items),'files;',len(cal),'calibration trajectories')
