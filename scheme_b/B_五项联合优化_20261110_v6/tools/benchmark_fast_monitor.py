from common import *
import subprocess,numpy as np,csv
from csim_binary import output
assert read(ROOT/'reports/fast_monitor96_equivalence.json')['status'].startswith('PASS96_')
spec=read(ROOT/'config/fast_monitor_protocol.json');folder=WORK/'timing_paired';folder.mkdir(exist_ok=False)
exe=dict(baseline=Path('E:/B_remaining_optimization_20261109_v4/csim/b4_closed_loop_verified.exe'),fast=Path(spec['exe']))
rows=[];trials=[]
for case in spec['paired_timing_cases']:
 for trial,name in enumerate(spec['order_per_case']):
  target=folder/(f'{case}_{trial}_{name}.bin');p=subprocess.run([str(exe[name]),str(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs')/(case+'.bin')),str(target)],capture_output=True,timeout=120);assert p.returncode==0
  a=output(target);times=a['period_ms'].ravel();assert len(times)==6000 and np.isfinite(times).all()
  rows.extend(dict(case_id=case,trial=trial,backend=name,period=i,elapsed_ms=float(t)) for i,t in enumerate(times))
  trials.append(dict(case_id=case,trial=trial,backend=name,actual_exit_code=p.returncode,first_period_ms=float(times[0]),p99_ms=float(np.quantile(times,.99)),maximum_ms=float(max(times))))
summaries={}
for name in ['baseline','fast']:
 t=np.array([r['elapsed_ms'] for r in rows if r['backend']==name]);summaries[name]=dict(samples=len(t),p50_ms=float(np.median(t)),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(max(t)),one_ms_pass=bool(max(t)<=1),p99_target_pass=bool(np.quantile(t,.99)<=.8),first_periods_included=12)
gain=100*(1-summaries['fast']['p99_ms']/summaries['baseline']['p99_ms'])
write(ROOT/'reports/paired_timing_acceptance.json',dict(status='ALL24_FRESH_PROCESS_TIMING_TRIALS_COMPLETED',summaries=summaries,p99_change_percent_reduction=gain,trials=trials,outliers_filtered=0,hardware_WCET=False,scope=spec))
with (ROOT/'reports/paired_timing_144000_periods.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('TIMING_COMPLETE '+json.dumps(summaries),flush=True)
