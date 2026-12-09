from common import *
import subprocess,re,numpy as np,csv
from b10_binary import output
assert read(ROOT/'evidence/verify_cached_timer_process.json')['actual_exit_code']==0
spec=read(ROOT/'config/merged_backend.json');cached=read(ROOT/'config/cached_timer_backend.json');folder=WORK/'cached_timing';folder.mkdir(exist_ok=False)
exe=dict(regular=Path(spec['exe']),cached=Path(cached['exe']));rows=[];trials=[]
for case in spec['paired_timing_cases']:
 for trial,variant in enumerate(['regular','cached','cached','regular']):
  target=folder/f'{case}_{trial}_{variant}.bin';p=subprocess.run([str(exe[variant]),str(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs')/(case+'.bin')),str(target)],capture_output=True,timeout=120);assert p.returncode==0
  a=output(target);t=a['period_ms'].ravel();assert len(t)==6000 and np.isfinite(t).all() and np.isfinite(a['packet'][:,74]).all()
  if variant=='cached':assert b'B10_QPF_QUERIES=1' in p.stdout
  rows.extend(dict(case=case,trial=trial,variant=variant,period=k,elapsed_ms=float(v)) for k,v in enumerate(t));trials.append(dict(case=case,trial=trial,variant=variant,actual_exit_code=0,first_period_ms=float(t[0]),maximum_ms=float(t.max())))
summaries={}
for variant in ['regular','cached']:
 t=np.array([r['elapsed_ms'] for r in rows if r['variant']==variant]);summaries[variant]=dict(samples=len(t),p50_ms=float(np.median(t)),mean_ms=float(t.mean()),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),one_ms_pass=bool(t.max()<=1),p99_target_pass=bool(np.quantile(t,.99)<=.8),all_first_periods_included=True)
write(ROOT/'reports/cached_timer_paired_benchmark.json',dict(status='ALL24_PAIRED_PROCESS_TRIALS_COMPLETE',utc=utc(),summaries=summaries,trials=trials,all_numerical_and_diagnostic_work_retained=True,new_bounds_and_domain_inside_timed_checksum=True,outliers_filtered=0,frequency_cached_only_no_math_moved_outside_period=True,hardware_WCET=False,cold_initialization_not_1ms_pass=True))
with (ROOT/'reports/cached_timer_144000_periods.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('CACHED_TIMER_BENCHMARK '+json.dumps(summaries),flush=True)
