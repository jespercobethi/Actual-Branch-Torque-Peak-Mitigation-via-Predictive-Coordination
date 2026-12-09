from v37_validation_common import *
from v37_pipeline_binary import output
import re
verify_policy();assert read(P36/'pipeline_equivalence.json')['all_physics_actions_and_new_diagnostics_pass']
for kind in ['mex','full']:
 for session in [1,2]:assert read(ROOT/'evidence'/f'v37_{kind}_session{session}_process.json')['actual_exit_code']==0
profile=read(E36/'pipeline_frozen.json');assert sha(profile['exe'])==profile['sha256']
folder=W36/'timing';folder.mkdir(exist_ok=False)
write(E36/'timing_start.json',dict(utc=utc(),before_outcomes=True,case_ids=VALIDATION['serial_timing_cases'],
      trials_per_case=2,all_process_first_cycles_included=True,outliers_removed=0,best_run_selection=False,
      no_owned_parallel_simulations=True,normal_process_priority=True,p99_gate_ms=.8,max_gate_ms=1.,hardware_WCET=False,
      timer=profile['cyclic_timer'],raw_per_period_times_preserved=True,dense_duplicates_removed_after_SHA=True))
rows=[];trials=[]
for case in VALIDATION['serial_timing_cases']:
 for trial in [1,2]:
  storage_guard();target=folder/f'{case}_trial{trial}.bin';source=W36/'acceptance'/(case+'_calibrated_input.bin')
  p=subprocess.run([profile['exe'],str(source),str(target)],capture_output=True,timeout=180)
  assert p.returncode==0,p.stderr.decode(errors='replace')
  a=output(target);t=a['period_ms'].ravel();assert len(t)==6000 and np.isfinite(t).all()
  init=re.search(r'initialization_ms=([0-9.]+)',p.stdout.decode(errors='replace'))
  record=dict(case=case,trial=trial,actual_exit_code=0,first_period_ms=float(t[0]),p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),
      initialization_IO_allocation_ms=float(init.group(1)) if init else None,output_sha256=sha(target))
  if t.max()<=1:target.unlink();record['dense_duplicate_removed']=True
  else:record['failed_timing_dense_output_retained']=str(target)
  trials.append(record)
  rows.extend(dict(case=case,trial=trial,period=i+1,serial_cycle_ms=float(value)) for i,value in enumerate(t))
  progress('FORMAL_SERIAL_TIMING',completed_trials=len(trials),planned_trials=12,case=case,trial=trial,maximum_ms=float(t.max()))
values=np.array([q['serial_cycle_ms'] for q in rows]);p99=float(np.quantile(values,.99));maximum=float(values.max())
with (P36/'serial_timing_72000.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
write(P36/'serial_timing.json',dict(utc=utc(),status='ALL12_PREDECLARED_SERIAL_TRIALS_COMPLETE',samples=len(values),
      p50_ms=float(np.median(values)),p99_ms=p99,maximum_ms=maximum,p99_gate_pass=p99<=.8,max_gate_pass=maximum<=1.,
      full_finite_PC_cyclic_gate_pass=p99<=.8 and maximum<=1.,all_first_periods_included=True,outliers_removed=0,
      over_one_ms=[q for q in rows if q['serial_cycle_ms']>1.],trials=trials,
      timer=profile['cyclic_timer'],cold_configuration_IO_allocation_not_within_1ms=True,hardware_WCET=False,
      numerical_outputs_observed_by_volatile_checksum_inside_timer=True))
progress('FORMAL_SERIAL_TIMING_COMPLETE',gate_pass=p99<=.8 and maximum<=1.,p99_ms=p99,maximum_ms=maximum)
