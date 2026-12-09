from pathlib import Path
import json,csv,sys
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
from evaluate_gates import evaluate
base=[]
for stage in ['stress','validation']:
    base.extend(r for r in csv.DictReader((OLD/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost')
report=[]
for folder in sorted((ROOT/'results').glob('pilot_*')):
    path=folder/'summary.csv'
    if not path.exists():continue
    rows=list(csv.DictReader(path.open(encoding='utf-8-sig')))
    if len(rows)<6:continue
    d=evaluate(base+rows,'modal_credit',dict(excess_integral_Nms=1e-6,excess_duration_s=.0001))
    ss=[r for r in rows if r['case_id'].startswith('S')];lookup={r['case_id']:r for r in base}
    d['pilot']=folder.name;d['stress_all4_mean_peak_reduction_percent']=100*(1-sum(float(r['tau_peak_Nm']) for r in ss)/sum(float(lookup[r['case_id']]['tau_peak_Nm']) for r in ss))
    report.append(d)
    print(json.dumps({k:d[k] for k in ['pilot','stress_all4_mean_peak_reduction_percent','additional_performance_pass','primary_existing_gate_pass','worst']},indent=2))
(ROOT/'reports/pilot_gate_summary.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
