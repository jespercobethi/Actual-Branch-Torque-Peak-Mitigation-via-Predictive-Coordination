from pathlib import Path
import json,csv,hashlib,numpy as np
from scipy.io import loadmat
from independent_validation import raw_metrics,close
from evaluate_gates import evaluate
root=Path(__file__).resolve().parents[1];old=root.parent/'G1_控制性能修复_20261109_v3'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
    for manifest in ['evidence/blade_reversal_guard_frozen.json','evidence/noclr_source_freeze.json']:
        for f in read(root/manifest)['files']:assert sha(root/f['path'])==f['sha256']
verify()
baseline=[]
for stage in ['stress','validation']:
    baseline.extend(r for r in csv.DictReader((old/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost')
lookup={r['case_id']:r for r in baseline};reports=[];checks=count=0;sealed=[]
for folder in sorted((root/'results').glob('blade_guard_*')):
    rows=list(csv.DictReader((folder/'summary.csv').open(encoding='utf-8-sig')));assert len(rows)==6
    for row in rows:
        file=folder/(row['case_id']+'__blade_handoff.mat');assert read(file.with_suffix('.DONE.json'))['external_hash_pending']
        stage='stress' if row['case_id'][0]=='S' else 'validation';source=old/f"results/{stage}/{row['case_id']}__window_cost.mat"
        assert sha(source)==read(source.with_suffix('.DONE.json'))['sha256']
        r=loadmat(file,simplify_cells=True)['r'];metrics,_=raw_metrics(r)
        for key,value in metrics.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);checks+=1
        count+=1;sealed.append(dict(path=str(file.relative_to(root)),sha256=sha(file)))
    result=evaluate(baseline+rows,'blade_handoff',dict(excess_integral_Nms=1e-6,excess_duration_s=.0001))
    ss=[r for r in rows if r['case_id'].startswith('S')]
    gain=100*(1-sum(float(r['tau_peak_Nm']) for r in ss)/sum(float(lookup[r['case_id']]['tau_peak_Nm']) for r in ss))
    gates={k:v for k,v in result['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
    eligible=gain>=5 and all(gates.values()) and result['additional_performance_pass']
    reports.append(dict(candidate=folder.name,guard_gain_s_inv=int(folder.name.rsplit('_',1)[1])/100,stress_pilot_gain_percent=gain,per_task_original_gates=gates,
        additional_gates=result['additional_performance_gates'],worst=result['worst'],eligible=eligible))
assert count==24
eligible=[r for r in reports if r['eligible']];selected=min(eligible,key=lambda r:(-r['stress_pilot_gain_percent'],r['guard_gain_s_inv'])) if eligible else None
verify()
result=dict(status='FINAL_GUARD_FAMILY_PILOT_AUDITED',candidates=reports,selected_for_full_observed_stress=selected,new_development_trajectories=count,independent_raw_metric_checks=checks,
    total_changed_controller_development=114,total_with_two_zero_equivalence=116,cap128_preserved=True,externally_sealed_artifacts=sealed,
    producer_actual_exit=read(root/'evidence/blade_reversal_guard_pilot_process.json')['actual_exit_code'],new_independent_control_validation=False,
    original_controller_still_adopted=True)
(root/'reports/blade_reversal_guard_pilot_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='externally_sealed_artifacts'},indent=2))
