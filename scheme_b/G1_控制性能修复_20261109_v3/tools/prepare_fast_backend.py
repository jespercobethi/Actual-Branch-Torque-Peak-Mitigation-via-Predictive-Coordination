from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'src/+g1fast'
assert not (folder/'controller_step.m').exists()
s=(ROOT/'src/+g1e/controller_step.m').read_text(encoding='utf-8')
s=s.replace('bweek2.predictor_nodes(P,h)','g1fast.prepare_nodes(P,h)').replace('bweek2.predict_nodes(','g1fast.predict_nodes(').replace('bweek2.allocate_window(','g1fast.allocate_window(')
(folder/'controller_step.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1e/simulate.m').read_text(encoding='utf-8').replace('g1e.controller_step(','g1fast.controller_step(')
(folder/'simulate.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1e/run_stage.m').read_text(encoding='utf-8').replace('g1e.simulate(','g1fast.simulate(')
s=s.replace("root=setup_g1();", "root=setup_g1();addpath(fullfile(root,'native/bin'));assert(startsWith(which('qp_box3_mex'),fullfile(root,'native/bin')));")
(folder/'run_stage.m').write_text(s,encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace('g1.run_stage(','g1fast.run_stage(')
(ROOT/'tools/run_stage_fast.ps1').write_text(s,encoding='utf-8')
entries=[dict(path=p.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for directory in ['src/+g1fast','native'] for p in sorted((ROOT/directory).rglob('*')) if p.is_file()]
(ROOT/'evidence/fast_backend_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('same equations and convex objective, native QP and fixed-map cache prepared; equivalence validation pending')
