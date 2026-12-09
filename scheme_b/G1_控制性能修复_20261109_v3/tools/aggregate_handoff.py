from pathlib import Path
import json,csv,sys
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1];rows=[]
for name in ['development_reference','handoff_probe','handoff_full']:
    p=ROOT/'results'/name/'summary.csv'
    if p.exists():rows.extend(csv.DictReader(p.open(encoding='utf-8-sig')))
candidate=[r for r in rows if r['variant']=='blade_handoff']
if '--partial' not in sys.argv:assert len(candidate)==56,len(candidate)
d=evaluate(rows,'blade_handoff')
(ROOT/'reports/handoff_development_gate.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in d.items() if k!='case_details'},indent=2))
