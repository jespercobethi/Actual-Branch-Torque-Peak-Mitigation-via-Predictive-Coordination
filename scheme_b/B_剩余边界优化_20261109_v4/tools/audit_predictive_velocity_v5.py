from pathlib import Path
import json,csv,hashlib,numpy as np
from scipy.io import loadmat
from scipy.linalg import expm
from scipy.signal import lfilter
from independent_validation import raw_metrics,close
from evaluate_gates import evaluate
from study_monitor import model,numeric_parameters
root=Path(__file__).resolve().parents[1];old=root.parent/'G1_控制性能修复_20261109_v3'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for f in read(root/'evidence/predictive_v5_source_freeze.json')['files']:assert sha(root/f['path'])==f['sha256']
assert read(root/'evidence/predictive_v5_pilot_process.json')['actual_exit_code']==0
base=[]
for stage in ['stress','validation']:
    base.extend(r for r in csv.DictReader((old/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost')
lookup={r['case_id']:r for r in base};candidates=[];seals=[];checks=0;total=0;max_velocity_error=0.;active_count=0
for folder in sorted((root/'results').glob('predictive_v5_*')):
    rows=list(csv.DictReader((folder/'summary.csv').open(encoding='utf-8-sig')));assert len(rows)==6;tag=rows[0]['variant'];local_active=local_unmet=0
    for row in rows:
        path=folder/(row['case_id']+'__'+tag+'.mat');data=loadmat(path,simplify_cells=True);r=data['r'];raw,_=raw_metrics(r)
        for key,value in raw.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);checks+=1
        P=numeric_parameters(r['cfg']['controller']);A,B,E,_=model(P,[.03],return_base=True);aug=np.zeros((15,15));aug[:11,:11]=A;aug[:11,11:14]=B;aug[:11,14:]=E;F=expm(aug*.03)
        Y=np.asarray(r['measurements'],dtype=float)[:-1:10];motion=r['motion'];tau=np.array([d['estimated_branch_torque'] for d in motion]);relative=Y[:,[1,5,9]]/P['N']-Y[:,13,None]
        elastic=P['k']*(Y[:,[0,4,8]]/P['N']-Y[:,12,None])+P['c']*relative;alpha=np.exp(-P['observer_bandwidth']*.001);lp=np.empty_like(elastic)
        for i in range(3):lp[:,i]=lfilter([1-alpha],[1,-alpha],elastic[:,i],zi=[alpha*elastic[0,i]])[0]
        fused=tau+elastic-lp;Ua=P['N']*1.5*P['p']*(P['psi']*Y[:,[3,7,11]]+(P['Ld']-P['Lq'])*Y[:,[2,6,10]]*Y[:,[3,7,11]])
        X=np.column_stack([Y[:,12,None]+(fused-P['c']*relative)/P['k'],Y[:,12],Y[:,[1,5,9]]/P['N'],Y[:,13],Ua])
        U=np.array([d['U_requested'] for d in motion]);M=np.array([d['g1_blade_load_est_Nm'] for d in motion]);expected=X@F[7,:11]+U@F[7,11:14]+M*F[7,14]
        after=np.array([d['v5_velocity_after_rad_s'] for d in motion]);floor=np.array([d['v5_guard_floor_rad_s'] for d in motion]);active=np.isfinite(after)
        assert np.array_equal(active,np.array([d['g1_activation']>0 for d in motion]));difference=float(abs(expected[active]-after[active]).max()) if active.any() else 0.;assert difference<1e-8
        max_velocity_error=max(max_velocity_error,difference);local_active+=int(active.sum());local_unmet+=int(np.sum(after[active]<floor[active]-1e-8))
        credit=np.array([d['g1_credit_Nms'] for d in motion]);prev=np.r_[0,credit[:-1]];T=np.array([d['g1_shaped_total_Nm'] for d in motion]);Tb=np.array([d['w4_base_total_Nm'] for d in motion]);want=np.where(active,prev+.001*(T-Tb),prev)
        assert abs(want-credit).max()<1e-7
        cap=np.asarray(r['capacity_reported'],dtype=float)[:-1:10]*P['N']*P['Kt'];assert np.max(np.abs(U)-cap)<1e-4
        seals.append(dict(path=str(path.relative_to(root)),sha256=sha(path)));total+=1
    result=evaluate(base+rows,tag,dict(excess_integral_Nms=1e-6,excess_duration_s=.0001))
    percase={k:v for k,v in result['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
    extra={k:v for k,v in result['additional_performance_gates'].items() if k!='all_mean_peak_not_increased'}
    ss=[r for r in rows if r['case_id'][0]=='S'];gain=100*(1-sum(float(r['tau_peak_Nm']) for r in ss)/sum(float(lookup[r['case_id']]['tau_peak_Nm']) for r in ss))
    eligible=all(percase.values()) and all(extra.values())
    candidates.append(dict(candidate=tag,stress_representative_gain_percent=gain,per_case_original_gates=percase,additional_gates=extra,worst=result['worst'],eligible_for_full_observed_stress=eligible,guard_active_updates=local_active,nominal_projected_velocity_floor_still_unmet_updates=local_unmet))
    active_count+=local_active
assert total==12
report=dict(status='V5_PREDICTIVE_VELOCITY_DEVELOPMENT_AUDITED',candidates=candidates,changed_controller_trajectories=12,zero_gain_regression_trajectories=1,
    independent_raw_metric_checks=checks,independent_nominal_velocity_checks=active_count,maximum_nominal_velocity_reconstruction_error_rad_s=max_velocity_error,
    source_frozen_before_v5_runs=True,old_new40_interval_tasks_used_for_control_development=False,eligible_candidates=[r['candidate'] for r in candidates if r['eligible_for_full_observed_stress']],
    new_actor_adopted=False,new_independent_control_validation=False,original_stress_5percent_target_still_unmet=True,
    interpretation='Finite tested families only. Tracking/reversal benefits cannot substitute for failed actual-branch peak/excess gates; no global infeasibility theorem.',artifacts=seals)
(root/'reports/predictive_velocity_v5_development_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='artifacts'},indent=2))
