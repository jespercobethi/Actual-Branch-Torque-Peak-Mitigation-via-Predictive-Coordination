"""Make a new simulator entry without editing frozen G0 sources."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
source=root/'source_g0/matlab/+bweek4/simulate.m'
text=source.read_text(encoding='utf-8-sig').replace('function res=simulate(', 'function res=simulate_repair(',1)
old='bweek4.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options)'
assert text.count(old)==1
text=text.replace(old,'controller_repair(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options)')
(root/'src/simulate_repair.m').write_text(text,encoding='utf-8')
files=[]
for folder in ['src','config','tests']:
    for p in (root/folder).rglob('*'):
        if p.is_file(): files.append(dict(path=p.relative_to(root).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(root/'evidence/development_round1_source_manifest.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
print('prepared new simulator; source manifest frozen')
