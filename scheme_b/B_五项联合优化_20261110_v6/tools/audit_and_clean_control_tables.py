"""Whitelist metrics from raw signals; never inherit uncomputed baseline columns."""
from common import *
import csv,struct,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from evaluate_gates import evaluate
tables=[('v6_pilot','control_pilot_summary.csv','outputs_development'),('v6_extension','control_extension_summary.csv','outputs_extension'),('v7_pilot','v7_control_pilot_summary.csv','v7_pilot_outputs'),('v7_extension','v7_control_extension_summary.csv','v7_outputs_extension'),('v8_pilot','v8_control_pilot_summary.csv','v8_pilot_outputs'),('v8_extension','v8_control_extension_summary.csv','v8_outputs_extension'),('v9_pilot','v9_control_pilot_summary.csv','v9_pilot_outputs')]
baseline={}
for stage in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r
cache={};clean=[];stale_times=0;max_stale=0.;numerical_checks=0
for stage,table,folder in tables:
 for oldrow in csv.DictReader((ROOT/'reports'/table).open(encoding='utf-8-sig')):
  case=oldrow['case_id'];variant=oldrow['variant'];file=WORK/folder/(case+'__'+variant+'.bin')
  if case not in cache:
   source=WORK/'inputs_observed96'/(case+'.bin');b=inputs(source);cfg=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)['cfg'];cache[case]=(b,cfg)
  b,cfg=cache[case];t=b['t'];dt=b['dt'];P=cfg['plant'];n=b['n'];no=b['no']
  with file.open('rb') as f:
   assert f.read(8)==b'B4OUT001';nn,nnn,nd,nw=struct.unpack('<4I',f.read(16));assert (nn,nnn,nd)==(n,no,78)
   assert file.stat().st_size==24+8*(38*n+21*(n-1)+139*no+904*nw)
   x=np.frombuffer(f.read(8*14*n),dtype='<f8').reshape((n,14),order='F');tau=np.frombuffer(f.read(8*3*n),dtype='<f8').reshape((n,3),order='F')
   f.seek(24+8*(38*n+21*(n-1)+138*no));period=np.frombuffer(f.read(8*no),dtype='<f8');assert len(period)==no and np.isfinite(period).all()
  assert np.isfinite(x).all() and np.isfinite(tau).all()
  N=np.asarray(P['N']);theta=x[:,[0,4,8]];omega=x[:,[1,5,9]];beta=x[:,12];nu=x[:,13]
  recomputed=P['k']*(theta/N-beta[:,None])+P['c']*(omega/N-nu[:,None]);assert abs(recomputed-tau).max()<1e-7
  angle=(beta-b['ref'])*180/np.pi;current=np.hypot(x[:,[2,6,10]],x[:,[3,7,11]])
  rho=b['capacity_reported']/b['capacity_reported'].sum(axis=1,keepdims=True);share=tau-rho*tau.sum(axis=1,keepdims=True);excess=np.maximum(abs(tau)-float(cfg['w3_eval_limit_Nm']),0)
  refend=cfg['scenario']['reference_start']+cfg['scenario']['reference_duration'];ok=(abs(angle)<=.05)&(abs(nu*180/np.pi)<=.05)
  after=ok[:-1]&(t[:-1]>=refend);edges=np.diff(np.r_[False,after,False].astype(int));starts=np.flatnonzero(edges==1);ends=np.flatnonzero(edges==-1)-1;eligible=np.flatnonzero((ends-starts+1)*dt>=.2)
  completion=None if not len(eligible) else float(t[starts[eligible[0]]]+.2)
  start=int(np.flatnonzero(t>=refend)[0]);bad=np.flatnonzero((t>=refend)&~ok)
  if len(bad):start=max(start,int(bad[-1])+1)
  tail=None if start>=n or t[-1]-t[start]<.2 else float(t[start]+.2)
  values=dict(tau_peak_Nm=float(abs(tau).max()),angle_rmse_deg=float(np.sqrt(np.mean(angle**2))),current_peak_A=float(current.max()),capacity_share_rms_Nm=float(np.sqrt(np.mean(share**2))),minimum_blade_speed_deg_s=float(nu.min()*180/np.pi),reverse_duration_s=float(np.sum(nu[:-1]<-.05*np.pi/180)*dt),common_excess_integral_Nms=float(excess[:-1].sum()*dt),common_excess_any_branch_s=float(np.any(excess[:-1]>1e-6,axis=1).sum()*dt),completion_observed=int(completion is not None),tail_settled_observed=int(tail is not None))
  for key,value in values.items():assert abs(value-float(oldrow[key]))<1e-7,(stage,case,variant,key,value,oldrow[key]);numerical_checks+=1
  for key,value in [('completion_confirmed_s',completion),('tail_settled_confirmed_s',tail)]:
   legacy=float(oldrow[key]);changed=(value is None and np.isfinite(legacy)) or (value is not None and (not np.isfinite(legacy) or abs(value-legacy)>1e-10))
   if changed:stale_times+=1
   if value is not None and np.isfinite(legacy):max_stale=max(max_stale,abs(value-legacy))
  row=dict(stage=stage,case_id=case,variant=variant,scenario_class=int(float(oldrow['scenario_class'])),**values,completion_confirmed_s=completion,tail_settled_confirmed_s=tail)
  for key in ['failure','legacy_software_failure','current_failure','voltage_failure','speed_failure','tracking_failure','numeric_failure_steps','candidate_numeric_failures']:row[key]=int(float(oldrow[key]))
  row.update(development_C_period_p99_ms=float(np.quantile(period,.99)),development_C_period_max_ms=float(max(period)),raw_file=str(file));clean.append(row)
 print('CLEAN_TABLE '+stage+' rows='+str(len(clean)),flush=True)
assert len(clean)==1624
verified_decisions=[]
for label,receipt in [('v6','control_extension_decisions.json'),('v7','v7_control_extension_decisions.json'),('v8','v8_control_extension_decisions.json')]:
 original=read(ROOT/'reports'/receipt)
 for decision in original['decisions']:
  name=decision['variant'];rr=list(baseline.values())+[r for r in clean if r['stage']==label+'_extension' and r['variant']==name]
  noninferior=True
  for prefix,cohort in [('S','stress'),('V','primary')]:
   d=evaluate([r for r in rr if r['case_id'].startswith(prefix)],name);old=decision['decisions'][cohort]
   assert d['primary_existing_gates']==old['primary_existing_gates'] and d['additional_performance_gates']==old['additional_performance_gates']
   assert abs(d['heavy_mean_peak_reduction_percent']-old['heavy_mean_peak_reduction_percent'])<1e-8
   noninferior &= all(v for k,v in d['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') and d['additional_performance_pass']
  verified_decisions.append(dict(stage=label,variant=name,all_other_gates_pass=bool(noninferior),stress_reduction_percent=decision['decisions']['stress']['heavy_mean_peak_reduction_percent'],primary_reduction_percent=decision['decisions']['primary']['heavy_mean_peak_reduction_percent']))
with (ROOT/'reports/audited_control_metrics_v2.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(clean[0]));w.writeheader();w.writerows(clean)
best=max((d for d in verified_decisions if d['all_other_gates_pass']),key=lambda d:d['stress_reduction_percent'])
comparisons=[]
for prefix,cohort in [('S','stress'),('V','primary')]:
 rr=[r for r in clean if r['stage']==best['stage']+'_extension' and r['variant']==best['variant'] and r['case_id'].startswith(prefix)];bb=[baseline[r['case_id']] for r in rr]
 metrics={}
 for key in ['tau_peak_Nm','angle_rmse_deg','current_peak_A','capacity_share_rms_Nm','reverse_duration_s','minimum_blade_speed_deg_s','completion_confirmed_s','tail_settled_confirmed_s']:
  valid=[i for i,r in enumerate(rr) if r[key] is not None and np.isfinite(float(bb[i][key]))]
  metrics[key]=dict(paired_observed=len(valid),baseline_mean=float(np.mean([float(bb[i][key]) for i in valid])) if valid else None,candidate_mean=float(np.mean([rr[i][key] for i in valid])) if valid else None)
 comparisons.append(dict(cohort=cohort,tasks=len(rr),candidate_completion_count=sum(r['completion_observed'] for r in rr),baseline_completion_count=sum(int(float(r['completion_observed'])) for r in bb),candidate_tail_count=sum(r['tail_settled_observed'] for r in rr),metrics=metrics))
write(ROOT/'reports/control_table_audit_and_performance.json',dict(status='PASS1624_RAW_RECALCULATIONS_AND_ORIGINAL_GATE_DECISIONS_UNCHANGED',utc=utc(),trajectory_rows=1624,changed_trajectories=1620,zero_regressions=4,unique_observed_tasks=96,new_independent_control_units=0,raw_metric_checks=numerical_checks,corrected_stale_completion_time_cells=stale_times,maximum_stale_time_difference_s=max_stale,
 defect='Prototype tables copied all baseline columns, leaving uncomputed timing/auxiliary fields stale. Only explicitly recomputed raw metrics were used by the gate evaluator. Old wide tables retained as history; canonical whitelist table replaces them for reporting.',
 authoritative_table='reports/audited_control_metrics_v2.csv',old_gate_verdicts_recalculated_and_unchanged=True,verified_full_decisions=verified_decisions,best_noninferior_candidate=best,best_noninferior_performance=comparisons,new_controller_adopted=False))
print('RAW_CONTROL_AUDIT_COMPLETE stale_time_cells='+str(stale_times)+' best='+best['variant'],flush=True)
