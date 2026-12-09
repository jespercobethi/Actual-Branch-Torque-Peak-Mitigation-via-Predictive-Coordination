from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'src/+g1native'
s=(ROOT/'source_g0/matlab/+bweek4/simulate.m').read_text(encoding='utf-8-sig')
s=s.replace('bweek4.controller_step(','g1native.controller_step(')
old='pitch.validate_config(cfg); p=cfg.plant; P=cfg.controller; n=p.n;'
assert old in s
s=s.replace(old,old+"\nif ~strcmp(variant,'window_cost'),P.g1_native_cache=g1native.make_cache(P,nodes,options,variant);end")
old='[u,si,ci]=pitch.current_controller(y,applied,P,si,dt);'
assert s.count(old)==1
s=s.replace(old,"if strcmp(variant,'window_cost')\n    [u,si,ci]=pitch.current_controller(y,applied,P,si,dt);\n    else\n    [u,si,ci]=g1native.current_controller(y,applied,P,si,dt);\n    end")
(folder/'simulate.m').write_text(s,encoding='utf-8')
entries=[dict(path=p.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for d in ['src/+g1native','native','config/native_layout.json'] for p in (sorted((ROOT/d).rglob('*')) if (ROOT/d).is_dir() else [ROOT/d]) if p.is_file()]
(ROOT/'evidence/full_native_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('full native callback/simulation interface prepared; no physical plant/gains changed')
