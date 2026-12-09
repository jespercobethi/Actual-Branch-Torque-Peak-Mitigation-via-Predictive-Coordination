from pathlib import Path
import json,csv,hashlib,numpy as np
from scipy.io import loadmat
from independent_validation import raw_metrics,close
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
baseline=[]
for stage in ['stress','validation']:
    baseline.extend(r for r in csv.DictReader((OLD/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost')
lookup={r['case_id']:r for r in baseline};reports=[];checks=0;physical_files=0
for prefix in ['pilot_*','observer_*','modal_*']:
    for folder in sorted((ROOT/'results').glob(prefix)):
        path=folder/'summary.csv'
        if not path.exists():continue
        rows=list(csv.DictReader(path.open(encoding='utf-8-sig')));assert len(rows)==6
        for row in rows:
            file=folder/(row['case_id']+'__'+row['variant']+'.mat');done=json.loads(file.with_suffix('.DONE.json').read_text(encoding='utf-8-sig'));assert hashlib.sha256(file.read_bytes()).hexdigest()==done['sha256']
            r=loadmat(file,simplify_cells=True)['r'];metrics,_=raw_metrics(r)
            for key,value in metrics.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);checks+=1
            physical_files+=1
        variant=rows[0]['variant'];d=evaluate(baseline+rows,variant,dict(excess_integral_Nms=1e-6,excess_duration_s=.0001))
        ss=[r for r in rows if r['case_id'].startswith('S')];gain=100*(1-sum(float(r['tau_peak_Nm']) for r in ss)/sum(float(lookup[r['case_id']]['tau_peak_Nm']) for r in ss))
        primary_nondeg={k:v for k,v in d['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
        eligible=gain>=5 and all(primary_nondeg.values()) and d['additional_performance_pass']
        reports.append(dict(family=folder.name,observed_cases=6,stress_pilot_mean_peak_reduction_percent=gain,eligible_for_full_observed_screen=eligible,
            case_nondegradation=primary_nondeg,additional=d['additional_performance_gates'],worst=d['worst'],status='REJECTED' if not eligible else 'SCREEN_ELIGIBLE',
            stress_scope='Four observed group representatives S001,S005,S009,S013, not the old formal S003,S007,S011,S015 heavy subset; no formal stress acceptance claim from this pilot'))
assert physical_files==72 and not any(r['eligible_for_full_observed_screen'] for r in reports)
report=dict(status='ALL12_EXPLORATORY_CONTROLLERS_REJECTED_OR_BELOW_STRESS_TARGET',new_development_trajectories=physical_files,unique_observed_tasks=6,independent_raw_metric_checks=checks,
    candidates=reports,original_frozen_controller_retained=True,old_primary80_validation_not_relabelled=True,old_stress_5percent_target_still_unmet=True,
    algorithm_used_for_predictor_audit='original blade_handoff with unchanged actuator actions',interpretation='No jointly acceptable candidate found in these predeclared families; not a proof of global control infeasibility')
(ROOT/'reports/development_families_independent_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='candidates'},indent=2))
