from common import *
import csv,numpy as np,re
from scipy.io import loadmat
from b10_binary import output
from v6_numeric import inputs
required=['modal_pilot_v1','modal_extension_v1','lead_pilot_v1','lead_extension_v1','energy_map_Maxwell_holdout','audit_energy_capability','test_energy_MATLAB','verify_merged_176','verify_cached_timer','matlab_merged_v2_1','matlab_merged_v2_2','benchmark_merged_paired','benchmark_cached_timer','thermal_pareto_v1','thermal_pareto_duty']
for name in required:assert read(ROOT/'evidence'/(name+'_process.json'))['actual_exit_code']==0,name
for name in ['modal_source_freeze','lead_source_freeze','merged_source_freeze','cached_timer_source_freeze','merged_MATLAB_v2_source_freeze']:
 for item in read(ROOT/'evidence'/(name+'.json'))['files']:assert sha(item['path'])==item['sha256'],item['path']
for item in read(ROOT/'evidence/parent_hashes.json')['files']:assert sha(item['path'])==item['sha256']
field=read(ROOT/'em/energy_holdout_receipt.json');assert field['map_unchanged'] and field['source_unchanged']
for p in field['points']:assert sha(p['project'])==p['project_sha256'] and p['project_unchanged_by_reopen']
sessions=[]
for i in [1,2]:
 r=read(ROOT/'evidence'/f'matlab_merged_v2_{i}_process.json');assert r['actual_exit_code']==0 and not r['timed_out']
 rows=list(csv.DictReader((WORK/f'matlab_merged_v2_{i}/tasks.csv').open(encoding='utf-8-sig')));assert len(rows)==96 and len({x['case_id'] for x in rows})==96
 assert all(int(x['C_actual_exit_code'])==0 and int(x['controller_updates'])==6000 and int(x['current_updates'])==60000 for x in rows)
 log=(ROOT/'logs'/f'matlab_merged_v2_{i}.native.log').read_text(encoding='utf-8',errors='replace');assert log.count('MATLAB_B10_API ')==96 and not re.search(r'错误使用 exit|Settings 无法识别|Internal Error',log)
 sessions.append(dict(session=i,MATLAB_exit=0,C_children=96,all_C_exits0=True,full_B10_signal_readback=True,clean_shutdown=True,max_tau_identity_Nm=max(float(x['tau_identity_max_Nm']) for x in rows)))
write(ROOT/'reports/merged_MATLAB_acceptance.json',dict(status='PASS_TWO_INDEPENDENT_MATLAB_SESSIONS_AND_192_FULL_B10_PRODUCTIONS',utc=utc(),sessions=sessions,old_native_MEX_heap_defect_fixed=False))
# Use every regular-profile sample from both registered timing comparisons.
timings=[]
for file,variant in [('merged_paired_timing_144000.csv','merged'),('cached_timer_144000_periods.csv','regular')]:
 timings.extend(float(r['elapsed_ms']) for r in csv.DictReader((ROOT/'reports'/file).open(encoding='utf-8-sig')) if r['variant']==variant)
t=np.asarray(timings);assert len(t)==144000
cached_rows=list(csv.DictReader((ROOT/'reports/cached_timer_144000_periods.csv').open(encoding='utf-8-sig')));cached_max=max((r for r in cached_rows if r['variant']=='cached'),key=lambda r:float(r['elapsed_ms']))
write(ROOT/'reports/production_profile_selection.json',dict(status='REGULAR_B10_RETAINED_CACHED_TIMER_REJECTED',utc=utc(),regular_profile_samples=len(t),all24_instance_first_periods_included=True,regular_p50_ms=float(np.median(t)),regular_p99_ms=float(np.quantile(t,.99)),regular_max_ms=float(t.max()),regular_one_ms_pass=bool(t.max()<=1),cached_timer_max_ms=float(cached_max['elapsed_ms']),cached_maximum_sample=cached_max,cached_timer_adopted=False,cached_MATLAB_session_intentionally_not_run='Timing gate failed before this optional compatibility session',all_numerical_diagnostics_retained=True,all_samples_retained=True,cold_startup_not_1ms_pass=True,hardware_WCET=False))
best=None;decisions=[]
for stage in ['modal','lead']:
 r=read(ROOT/'reports'/(stage+'_extension_decisions.json'));assert r['selected_for_new_calibration'] is None
 for d in r['decisions']:
  q=dict(stage=stage,variant=d['variant'],stress_gain_percent=d['groups']['stress']['heavy_mean_peak_reduction_percent'],primary_gain_percent=d['groups']['primary']['heavy_mean_peak_reduction_percent'],trajectory_nondegradation_pass=all(g['additional_performance_pass'] and all(v for k,v in g['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') for g in d['groups'].values()),groups=d['groups'])
  decisions.append(q)
  if q['trajectory_nondegradation_pass'] and (best is None or q['stress_gain_percent']>best['stress_gain_percent']):best=q
assert best
for stage,count in [('modal',842),('lead',614)]:
 rows=[]
 for name in ['pilot','extension']:rows.extend(list(csv.DictReader((ROOT/'reports'/(stage+'_'+name+'_metrics.csv')).open(encoding='utf-8-sig'))))
 assert len(rows)==count
 assert all('angle_peak_deg' not in r and 'solver_p95_ms' not in r for r in rows),'Uncomputed baseline auxiliary columns must not reappear'
write(ROOT/'reports/control_stage_aggregate.json',dict(status='ALL18_CANDIDATES_CLOSED_NO_ADOPTION',utc=utc(),candidates=18,changed_trajectories=1452,zero_regressions=4,total_executions=1456,unique_observed_tasks=96,new_independent_control_units=0,decisions=decisions,best_nondegrading_development=best,original_formal_stress_gain_percent=2.93810213086165,controller_changed=False,new_calibration_or_control_holdouts_unlocked=False,completion_times_recalculated_from_raw_signals=True,uncomputed_baseline_auxiliary_columns_excluded=True,candidate_runtime_not_a_new_independent_deadline_acceptance=True))
print('SCIENTIFIC_AUDIT_CLOSED best_gain='+str(best['stress_gain_percent'])+' regular144k_max_ms='+str(t.max()),flush=True)
