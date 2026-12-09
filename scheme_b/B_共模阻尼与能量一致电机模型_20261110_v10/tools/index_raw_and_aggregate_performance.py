from common import *
import csv,os,time,numpy as np
begin=time.monotonic();files=[]
for current,dirs,names in os.walk(WORK,followlinks=False):
 dirs[:]=sorted(d for d in dirs if not Path(current,d).is_junction() and not Path(current,d).is_symlink() and d not in ['__pycache__','delivery','delivery_QA','archives'] and not d.startswith('cache'))
 if Path(current)==WORK/'build':dirs[:]=[]
 for name in sorted(names):
  p=Path(current,name)
  if name.endswith(('.lock','.semaphore','.pyc')):continue
  if p.parent==WORK/'build' and p.suffix.lower() not in ['.exe','.dll']:continue
  files.append(p)
target=ROOT/'reports/原始数值与工程_SHA256.json';assert not target.exists();records=[];total=0
for i,p in enumerate(files,1):
 size=p.stat().st_size;records.append(dict(path=str(p.relative_to(WORK)),bytes=size,sha256=sha(p)));total+=size
 if i%100==0 or i==len(files):
  write(ROOT/'evidence/raw_index_progress.json',dict(completed=i,planned=len(files),bytes=total,elapsed_s=time.monotonic()-begin));print('INDEX_RAW '+str(i)+'/'+str(len(files)),flush=True)
write(target,dict(status='ALL_DECLARED_SCIENTIFIC_RAW_AND_NATIVE_PROJECTS_HASHED',utc=utc(),actual_root=str(WORK),visible_junction=str(ROOT/'results'),files=records,unique_files=len(records),bytes=total,build_caches_excluded=True,failed_and_unadopted_profiles_retained=True,delivery_QA_outputs_separately_indexed=True))
baseline={};retained={}
for stage in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r
  elif r['variant']=='blade_handoff':retained[r['case_id']]=r
best=read(ROOT/'reports/control_stage_aggregate.json')['best_nondegrading_development'];rows=list(csv.DictReader((ROOT/'reports'/(best['stage']+'_extension_metrics.csv')).open(encoding='utf-8-sig')));selected=[r for r in rows if r['variant']==best['variant']]
metrics=['tau_peak_Nm','angle_rmse_deg','completion_confirmed_s','tail_settled_confirmed_s','current_peak_A','capacity_share_rms_Nm','reverse_duration_s','minimum_blade_speed_deg_s'];summaries=[]
for prefix,label in [('S','stress'),('V','primary')]:
 rr=[r for r in selected if r['case_id'].startswith(prefix)];summary={}
 for metric in metrics:
  valid=[r for r in rr if r[metric] not in ['',None] and np.isfinite(float(r[metric]))]
  summary[metric]=dict(paired_observed=len(valid),baseline_mean=float(np.mean([float(baseline[r['case_id']][metric]) for r in valid])) if valid else None,retained_actor_mean=float(np.mean([float(retained[r['case_id']][metric]) for r in valid])) if valid else None,candidate_mean=float(np.mean([float(r[metric]) for r in valid])) if valid else None)
 summaries.append(dict(cohort=label,tasks=len(rr),baseline_completion=sum(int(float(baseline[r['case_id']]['completion_observed'])) for r in rr),retained_completion=sum(int(float(retained[r['case_id']]['completion_observed'])) for r in rr),candidate_completion=sum(int(float(r['completion_observed'])) for r in rr),candidate_tail=sum(int(float(r['tail_settled_observed'])) for r in rr),metrics=summary))
write(ROOT/'reports/best_candidate_full_performance.json',dict(status='OBSERVED_DEVELOPMENT_DESCRIPTIVE_COMPARISON',utc=utc(),best=best['variant'],cohorts=summaries,new_independent_control_units=0,changed_controller_adopted=False,censored_times_not_imputed=True,raw_tables_are_explicit_computed_metric_whitelists=True))
print('RAW_INDEX_AND_PERFORMANCE_COMPLETE bytes='+str(total),flush=True)
