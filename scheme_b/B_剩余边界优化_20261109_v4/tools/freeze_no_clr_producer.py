from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1]
entry=root/'evidence/noclr_source_freeze.json';assert not entry.exists()
paths=set()
for folder in ['src','source_g0']:
    paths.update((root/folder).rglob('*.m'))
paths.update(root/'config'/name for name in ['frozen_algorithm.json','handoff_layout.json','monitor_config.json','stress_spec.json','noclr_producer_protocol.json'])
paths.update(root/'tools'/name for name in ['noclr_producer_entry.m','audit_no_clr_producer.py','run_no_clr_producer.ps1','independent_validation.py'])
paths.update(root/'native/bin'/name for name in ['g1_handoff_controller_mex.mexw64','g1_handoff_current_mex.mexw64','b4_monitor_mex.mexw64'])
rows=[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(paths)]
entry.write_text(json.dumps(dict(status='FROZEN_BEFORE_NOCLR_SOFTWARE_REPLAY',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=rows,new_statistical_units=0),indent=2),encoding='utf-8')
print('Frozen files:',len(rows))
