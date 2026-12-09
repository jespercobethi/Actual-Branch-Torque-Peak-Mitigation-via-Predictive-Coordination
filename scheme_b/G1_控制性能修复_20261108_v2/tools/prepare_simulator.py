from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'source_g0/matlab/+bweek4/simulate.m').read_text(encoding='utf-8-sig')
old='bweek4.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options)'
assert text.count(old)==1
text=text.replace(old,'g1.controller_step(y,r,cr,PP,s,cfg.numerics.motion_period,variant,nodes,options)')
(ROOT/'src/+g1/simulate.m').write_text(text,encoding='utf-8')
entries=[dict(path=p.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for folder in ['src','config','tests'] for p in sorted((ROOT/folder).rglob('*')) if p.is_file()]
(ROOT/'evidence/round1_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('prepared simulator with original plant/measurement/current integration unchanged')
