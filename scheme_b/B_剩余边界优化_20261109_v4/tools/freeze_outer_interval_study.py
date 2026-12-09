from pathlib import Path
import hashlib,json,datetime
root=Path(__file__).resolve().parents[1];target=root/'evidence/outer_interval_source_freeze.json';assert not target.exists()
shared=json.loads((root/'evidence/versioned_source_freeze.json').read_text(encoding='utf-8'))['files']
for f in shared:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256']
paths=list((root/'src/+gbounds').glob('*.m'))+[root/'config'/n for n in ['outer_interval_study_protocol.json','outer_interval_coefficients.mat']]+[root/'tools'/n for n in ['outer_interval_entry.m','audit_outer_interval_study.py','run_outer_interval_study.ps1']]
files=shared+[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
target.write_text(json.dumps(dict(status='FROZEN_BEFORE_NEW40_OUTER_INTERVAL_STUDY',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=files),indent=2),encoding='utf-8');print('Frozen',len(files),'files')
