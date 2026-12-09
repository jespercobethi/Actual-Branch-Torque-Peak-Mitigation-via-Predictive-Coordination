from common import *
import subprocess,numpy as np,re,csv
from b10_binary import output as new_output
from csim_binary import output as old_output
assert read(ROOT/'evidence/verify_merged_176_process.json')['actual_exit_code']==0
spec=read(ROOT/'config/merged_backend.json');folder=WORK/'paired_timing';folder.mkdir(exist_ok=False)
exe=dict(old=Path('E:/B_five_optimization_20261110_v6/build/fast_monitor.exe'),merged=Path(spec['exe']));rows=[];trials=[]
for case in spec['paired_timing_cases']:
 for trial,variant in enumerate(spec['paired_order']):
  target=folder/f'{case}_{trial}_{variant}.bin';p=subprocess.run([str(exe[variant]),str(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs')/(case+'.bin')),str(target)],capture_output=True,timeout=120);assert p.returncode==0
  a=new_output(target) if variant=='merged' else old_output(target);t=a['period_ms'].ravel();assert len(t)==6000 and np.isfinite(t).all()
  rows.extend(dict(case_id=case,trial=trial,variant=variant,period=k,elapsed_ms=float(v)) for k,v in enumerate(t));ready=re.search(r'initialization_ms=([0-9.]+)',p.stdout.decode())
  trials.append(dict(case_id=case,trial=trial,variant=variant,actual_exit_code=0,first_period_ms=float(t[0]),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),separate_initialization_ms=float(ready.group(1)) if ready else None))
summaries={}
for name in ['old','merged']:
 t=np.array([r['elapsed_ms'] for r in rows if r['variant']==name]);summaries[name]=dict(samples=len(t),p50_ms=float(np.median(t)),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),one_ms_pass=bool(t.max()<=1),p99_target_pass=bool(np.quantile(t,.99)<=.8),all12_process_first_periods_included=True)
with (ROOT/'reports/merged_paired_timing_144000.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/merged_paired_timing.json',dict(status='ALL24_MATCHED_TRIALS_COMPLETED',utc=utc(),summaries=summaries,trials=trials,all_new_interval_domain_products_inside_timed_checksum=True,outliers_filtered=0,IO_configuration_allocation_outside_cyclic_period=True,cold_initialization_not_1ms_certified=True,hardware_WCET=False))
print('MERGED_TIMING_COMPLETE '+json.dumps(summaries),flush=True)
