from pathlib import Path
import json,csv,sys
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1];rows=[]
for stage in ['blade_support_pilot','blade_support_full']:
    p=ROOT/'results'/stage/'summary.csv'
    if p.exists():rows.extend(list(csv.DictReader(p.open(encoding='utf-8-sig'))))
assert len({(r['case_id'],r['variant']) for r in rows})==len(rows)
if '--partial' not in sys.argv:assert len(rows)==96,len(rows)
out=dict(status='DEVELOPMENT_ONLY_NOT_INDEPENDENT_VALIDATION',rows=len(rows),decisions=[evaluate(rows,v) for v in ['blade_3','blade_5']])
(ROOT/'reports/development_original_gate.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps([{k:v for k,v in d.items() if k!='case_details'} for d in out['decisions']],ensure_ascii=True,indent=2))
