from round_20261112_common import *
import subprocess,numpy as np,csv,re
from round_20261112_pipeline_binary_v2 import output
assert read(RP/'pipeline_equivalence_v2.json')['all_physics_actions_and_new_diagnostics_pass'];assert completed_process('round_20261112_full_session1') and completed_process('round_20261112_full_session2')
verify_policy();profile=read(EP/'pipeline_frozen.json');assert sha(profile['exe'])==profile['sha256'];folder=W/'timing';folder.mkdir(exist_ok=False);rows=[];trials=[]
write(EP/'timing_start.json',dict(utc=utc(),policy=POLICY,case_ids=profile['timing_cases'],trials_per_case=2,normal_process_priority=True,no_owned_parallel_simulations_or_archives=True,all_process_first_cycles_included=True,outlier_filtering=0,no_best_run_selection=True,cyclic_p99_limit_ms=.8,cyclic_max_limit_ms=1,hardware_WCET=False))
for case in profile['timing_cases']:
 for trial in [1,2]:
  storage_guard();target=folder/f'{case}_trial{trial}.bin';source=W/'acceptance'/(case+'_calibrated_input.bin');p=subprocess.run([profile['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();a=output(target);t=a['period_ms'].ravel();assert len(t)==6000 and np.isfinite(t).all();init=re.search(r'initialization_ms=([0-9.]+)',p.stdout.decode());trials.append(dict(case=case,trial=trial,actual_exit_code=p.returncode,first_period_ms=float(t[0]),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),initialization_IO_allocation_ms=float(init.group(1)) if init else None,output=str(target),sha256=sha(target)))
  rows.extend(dict(case=case,trial=trial,period=i+1,serial_cycle_ms=float(v)) for i,v in enumerate(t));write(EP/'timing_progress.json',dict(completed_trials=len(trials),planned_trials=12,last_case=case));print('ROUND_TIMING '+case+' trial='+str(trial)+' max_ms='+str(t.max()),flush=True)
t=np.array([q['serial_cycle_ms'] for q in rows]);bad=[q for q in rows if q['serial_cycle_ms']>1];p99=float(np.quantile(t,.99));maximum=float(t.max())
with (RP/'serial_timing_72000.csv').open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
write(RP/'serial_timing.json',dict(utc=utc(),status='ALL12_PREDECLARED_TRIALS_COMPLETE',samples=len(t),p50_ms=float(np.median(t)),p99_ms=p99,maximum_ms=maximum,p99_gate_pass=p99<=.8,max_gate_pass=maximum<=1,full_finite_PC_cyclic_gate_pass=p99<=.8 and maximum<=1,all_first_periods_included=True,outlier_filtering=0,over_one_ms=bad,trials=trials,cold_initialization_not_1ms=True,hardware_WCET=False,scope=profile['cyclic_timer']))
print('ROUND_TIMING_COMPLETE full_gate='+str(p99<=.8 and maximum<=1),flush=True)
