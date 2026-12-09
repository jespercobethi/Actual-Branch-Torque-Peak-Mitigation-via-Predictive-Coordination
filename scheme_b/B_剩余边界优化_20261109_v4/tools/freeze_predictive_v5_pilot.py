from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1];target=root/'evidence/predictive_v5_source_freeze.json';assert not target.exists()
shared=json.loads((root/'evidence/msvc_combined_source_freeze.json').read_text(encoding='utf-8'))['files']
for f in shared:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256'],f['path']
paths=list((root/'src/+gpredv5b').glob('*.m'))+[root/p for p in ['config/predictive_velocity_stage_v5b.json','config/observer_60.json','native/predictive_velocity_v5b_mex.c','native/bin/predictive_v5b2/predictive_velocity_v5b_mex.mexw64','tools/predictive_velocity_v5_pilot_entry.m']]
items=shared+[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
target.write_text(json.dumps(dict(status='V5_PILOT_FROZEN_BEFORE_CANDIDATE_TRAJECTORIES',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=items,V4negative_results_retained=True,new40_not_control_development=True),indent=2),encoding='utf-8');print('Frozen',len(items),'entries')
