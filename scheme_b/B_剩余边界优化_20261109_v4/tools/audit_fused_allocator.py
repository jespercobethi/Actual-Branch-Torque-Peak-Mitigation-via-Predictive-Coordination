from pathlib import Path
import json,csv,hashlib,numpy as np
from scipy.io import loadmat
from independent_validation import raw_metrics,close
from evaluate_gates import evaluate
root=Path(__file__).resolve().parents[1];old=root.parent/'G1_控制性能修复_20261109_v3'
baseline=[]
for stage in ['stress','validation']:
    baseline.extend(r for r in csv.DictReader((old/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost')
lookup={r['case_id']:r for r in baseline};reports=[];checks=count=0
for folder in sorted((root/'results').glob('fused_allocator_*')):
    rows=list(csv.DictReader((folder/'summary.csv').open(encoding='utf-8-sig')));assert len(rows)==6
    for row in rows:
        file=folder/(row['case_id']+'__blade_handoff.mat');done=json.loads(file.with_suffix('.DONE.json').read_text(encoding='utf-8-sig'))
        assert hashlib.sha256(file.read_bytes()).hexdigest()==done['sha256']
        r=loadmat(file,simplify_cells=True)['r'];metrics,_=raw_metrics(r)
        for key,value in metrics.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);checks+=1
        count+=1
    result=evaluate(baseline+rows,'blade_handoff',dict(excess_integral_Nms=1e-6,excess_duration_s=.0001))
    ss=[r for r in rows if r['case_id'].startswith('S')]
    gain=100*(1-sum(float(r['tau_peak_Nm']) for r in ss)/sum(float(lookup[r['case_id']]['tau_peak_Nm']) for r in ss))
    gates={k:v for k,v in result['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
    eligible=gain>=5 and all(gates.values()) and result['additional_performance_pass']
    reports.append(dict(candidate=folder.name,stress_pilot_gain_percent=gain,per_task_original_gates=gates,additional_gates=result['additional_performance_gates'],worst=result['worst'],eligible=eligible))
assert count==18
result=dict(status='COMPLEMENTARY_ALLOCATOR_DEVELOPMENT_SCREEN_COMPLETE',candidates=reports,new_development_trajectories=count,independent_raw_metric_checks=checks,
    total_new_development_trajectories_excluding_zero_equivalence=90,zero_equivalence_extra=1,unique_observed_cases=6,
    producer_actual_exit=json.loads((root/'evidence/fused_allocator_pilot_process.json').read_text(encoding='utf-8-sig'))['actual_exit_code'],
    new_independent_control_validation=False,new_actor_selected=any(r['eligible'] for r in reports))
(root/'reports/fused_allocator_development_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result,indent=2))
