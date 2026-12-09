from pathlib import Path
import json,csv,math,numpy as np
from scipy.io import loadmat
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
c=json.loads((ROOT/'config/monitor_config.json').read_text(encoding='utf-8'));weight=c['weight']
rr=list(csv.DictReader((ROOT/'reports/monitor_observed_residuals.csv').open(encoding='utf-8-sig')))
baseline=[r for r in rr if float(r['weight'])==0];selected=[r for r in rr if float(r['weight'])==weight]
c['expanded_legacy_margins_Nm']={str(context):{str(h):1.1*max(float(r['max_abs_error_Nm']) for r in baseline if int(r['context'])==context and float(r['node_s'])==h) for h in c['nodes_s']} for context in [1,2]}
old=json.loads((OLD/'config/frozen_empirical_calibration.json').read_text(encoding='utf-8'));c['historical_K24_legacy_margins_Nm']=old['margins_Nm']['blade_handoff']
key=lambda r:(r['case_id'],f"{float(r['start_s']):.9f}")
be={key(r):r for r in baseline if abs(float(r['node_s'])-.001)<1e-12}
correction={key(r):max(abs(float(be[key(r)][f'error_{b}_Nm'])-float(r[f'error_{b}_Nm'])) for b in [1,2,3]) for r in selected if abs(float(r['node_s'])-.001)<1e-12}
features=[]
for stage in ['calibration','validation']:
    for path in (OLD/f'results/{stage}_windows').glob('*__blade_handoff_features.csv'):
        features.extend(dict(r,monitor_correction_1ms_Nm=correction[key(r)]) for r in csv.DictReader(path.open(encoding='utf-8-sig')))
for i in range(1,17):
    case=f'S{i:03}';r=loadmat(OLD/f'results/stress/{case}__blade_handoff.mat',simplify_cells=True)['r']
    errors=list(csv.DictReader((ROOT/f'results/expanded_cal_stress_windows/{case}__blade_handoff_errors.csv').open(encoding='utf-8-sig')))
    for t in sorted({float(row['start_s']) for row in errors}):
        ix=round(t/.0001);mi=round(t/.001);d=r['motion'][mi];y=r['measurements'][ix];cap=r['capacity_reported'][ix]
        row=dict(case_id=case,start_s=t,context=d['w4_context'],raw_error_deg=d['w4_raw_error_deg'],blade_speed_deg_s=d['w4_speed_deg_s'],
            received_capacity_min_A=min(cap),received_capacity_max_A=max(cap),slow_support_utilization=d['w4_support_utilization'],consistency_residual_Nm=d['w4_consistency_residual_Nm'],
            measured_dq_peak_A=float(np.hypot(y[[2,6,10]],y[[3,7,11]]).max()),estimated_branch_torque_peak_Nm=float(abs(d['estimated_branch_torque']).max()),
            fast_support_utilization=abs(d['g1_fast_load_estimate_Nm'])/max(d['w4_support_capacity_Nm'],1),monitor_correction_1ms_Nm=correction[(case,f'{t:.9f}')])
        features.append(row)
columns=['raw_error_deg','blade_speed_deg_s','received_capacity_min_A','received_capacity_max_A','slow_support_utilization','consistency_residual_Nm','measured_dq_peak_A','estimated_branch_torque_peak_Nm','fast_support_utilization','monitor_correction_1ms_Nm']
domains={}
for context in [1,2]:
    domains[str(context)]={}
    for col in columns:
        values=[float(r[col]) for r in features if int(float(r['context']))==context and math.isfinite(float(r[col]))]
        if values:
            lo,hi=min(values),max(values);pad=.1*(hi-lo);domains[str(context)][col]=dict(expanded_min=lo-pad-1e-12,expanded_max=hi+pad+1e-12)
        else:domains[str(context)][col]=None
c.update(observed_feature_domains=domains,domain_rule='Calibration ranges expanded by10%span; unknown feature is never zero; range membership does not imply deterministic validity',expanded_calibration_feature_windows=len(features),
    actor_status='FROZEN_V3_ACTOR_RETAINED; exploratory peak controllers are not deployed',fresh_scope='56 fresh predictor-audit tasks; not a new80paired control-performance acceptance')
(ROOT/'config/monitor_config.json').write_text(json.dumps(c,indent=2),encoding='utf-8');print(json.dumps(dict(status='MONITOR_CALIBRATION_COMPLETE',windows=len(features),weight=weight),indent=2))
