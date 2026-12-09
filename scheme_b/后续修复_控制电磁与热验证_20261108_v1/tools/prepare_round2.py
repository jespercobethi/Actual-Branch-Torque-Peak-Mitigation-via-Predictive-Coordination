from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
original=root/'evidence/development_round1_source_snapshot'
manifest=json.loads((original/'manifest.json').read_text(encoding='utf-8'))
for item in manifest:
    p=original/item['path']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==item['sha256'],item['path']
p=json.loads((root/'config/control_protocol.json').read_text(encoding='utf-8'))
p.update(version='B_remaining_repair_round2',first_round_variants=['window_cost','task_first_minimax'],round=2,changes=['nominal complementary elastic/momentum prediction estimate','same-state commanded-current peak guard','minimax only above 70 percent of 80 kNm research boundary'],activation_peak_fraction=.7,same_state_current_guard=True,trigger='Round1 D001 actual current +4.26%, D003 peak +1.25%; no final validation observed')
(root/'config/control_protocol_round2.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
text=(root/'src/run_development_round1.m').read_text(encoding='utf-8').replace('run_development_round1()','run_development_round2()',1).replace('config/control_protocol.json','config/control_protocol_round2.json').replace('results/development_round1','results/development_round2')
text=text.replace("'secondary_headroom_Nm',protocol.minimax.secondary_headroom_Nm);","'secondary_headroom_Nm',protocol.minimax.secondary_headroom_Nm,'activation_peak_fraction',protocol.activation_peak_fraction,'same_state_current_guard',protocol.same_state_current_guard);")
text=text.replace('evidence/control_progress.json','evidence/control_progress_round2.json').replace('evidence/baseline_regression_checks.json','evidence/baseline_regression_checks_round2.json')
(root/'src/run_development_round2.m').write_text(text,encoding='utf-8')
ps=(root/'tools/run_control.ps1').read_text(encoding='utf-8').replace("'development_round1'","'development_round2'").replace('run_development_round1();','run_development_round2();')
(root/'tools/run_control_round2.ps1').write_text(ps,encoding='utf-8')
files=[]
for folder in ['src','config','tests']:
    for f in sorted((root/folder).rglob('*')):
        if f.is_file():files.append(dict(path=f.relative_to(root).as_posix(),sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
(root/'evidence/development_round2_source_manifest.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
print('round2 source frozen; round1 snapshot hashes all verified')
