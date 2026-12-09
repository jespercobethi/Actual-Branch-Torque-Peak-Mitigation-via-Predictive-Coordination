from v36_common import *
from scipy.io import loadmat
import numpy as np
from v6_numeric import inputs
from v36_binary import output
from shortdelay_binary import output as previous_output
from control_metrics import row_from_signals
from evaluate_gates import evaluate

frozen();spec=protocol();builds=read(E36/'builds.json')['builds']
oldmetrics=csv_rows(ROOT/'reports/round_20261112_r1/acceptance_metrics.csv')
baseline={r['case_id']:r for r in oldmetrics if r['variant']=='window_cost'}
assert len(baseline)==96
jobs=[dict(case=case,group='stress',source=str(OLDROUND/'acceptance'/(case+'_calibrated_input.bin')),
           metadata=str(OLDROUND/'inputs'/(case+'_metadata.mat'))) for case in sorted(baseline) if case.startswith('S')]
jobs += [dict(case=case,group='primary',source=str(OLDROUND/'acceptance'/(case+'_calibrated_input.bin')),
              metadata=str(OLDROUND/'inputs'/(case+'_metadata.mat'))) for case in spec['screening_primary_cases']]
assert len(jobs)==21
assert not (P36/'screen_decision.json').exists()
write(E36/'screen_start.json',dict(utc=utc(),before_new_outputs=True,jobs=jobs,
       previously_observed_data_only=True,builds_sha256=sha(E36/'builds.json'),source_freeze_sha256=sha(E36/'source_freeze.json')))

def simulate(build,job,retain=False):
 storage_guard();case=job['case'];target=W36/'temporary'/(case+'__'+build['name']+'.bin');assert not target.exists()
 begin=time.monotonic();p=subprocess.run([build['exe'],job['source'],str(target)],capture_output=True,timeout=180)
 receipt=dict(case=case,variant=build['name'],actual_exit_code=p.returncode,elapsed_s=time.monotonic()-begin,
              stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
 assert p.returncode==0,receipt
 a=output(target);b=inputs(job['source']);cfg=loadmat(job['metadata'],simplify_cells=True)['cfg']
 row,energy=row_from_signals(a,b,cfg,case,build['name'],int(float(baseline[case]['scenario_class'])))
 row['screen_group']=job['group'];receipt['output_sha256']=sha(target);receipt['input_sha256']=sha(job['source'])
 assert a['packet'][:,16].max()<1e-4 and a['packet'][:,17].max()<1e-4
 assert a['held_current_check'].max()<1e-7
 if retain:receipt['retained_output']=str(target)
 else:target.unlink();receipt['disposable_output_removed_after_metrics']=True
 return row,a,b,receipt

disabled=builds[0];equivalence=[]
for case in ['S012','V059','V003']:
 job=next(q for q in jobs if q['case']==case);row,a,b,receipt=simulate(disabled,job)
 old=previous_output(OLDROUND/'acceptance'/(case+'__shortdelay_s900.bin'))
 exact=[k for k in old if k not in ['period_ms','packet']]
 assert all(np.array_equal(a[k],old[k],equal_nan=True) for k in exact),case
 mask=np.ones(a['packet'].shape[1],dtype=bool);mask[74]=False
 assert np.array_equal(a['packet'][:,mask],old['packet'][:,mask],equal_nan=True)
 equivalence.append(dict(**receipt,all_physical_actions_and_nontiming_diagnostics_exact=True))
 if case=='S012':
  k=int(np.argmin(a['x'][:,13]));j=k//10;start=max(0,j-25);end=min(len(a['packet']),j+26)
  trace=[dict(t=float(b['t'][10*n]),blade_speed_deg_s=float(a['x'][10*n,13]*180/np.pi),
              measured_speed_deg_s=float(a['measurements'][10*n,13]*180/np.pi),
              measured_acceleration=float(a['packet'][n,70]),recovery_fraction=float(a['packet'][n,78]),
              credit_Nms=float(a['packet'][n,68]),executed_total_Nm=float(a['packet'][n,14]),
              activation=float(a['packet'][n,59])) for n in range(start,end)]
  write(P36/'S012_previous_failure_local_trace.json',dict(utc=utc(),minimum_time_s=float(b['t'][k]),
        minimum_blade_speed_deg_s=float(a['x'][k,13]*180/np.pi),
        baseline_minimum_blade_speed_deg_s=float(baseline[case]['minimum_blade_speed_deg_s']),trace=trace,
        note='Trace diagnostic labels will be cross-checked against the layout header; offline true trajectory is not an actor input'))
write(E36/'disabled_equivalence.json',dict(utc=utc(),all_pass=True,cases=equivalence))
rows=[];receipts=[];decisions=[]
for build in builds[1:]:
 for job in jobs:
  row,a,b,receipt=simulate(build,job);rows.append(row);receipts.append(receipt)
  write(E36/'screen_processes_partial.json',receipts)
  progress('SCREEN',completed=len(rows),planned=126,variant=build['name'],case=job['case'])
 groups={}
 for group in ['stress','primary']:
  selected=[r for r in rows if r['variant']==build['name'] and r['screen_group']==group]
  groups[group]=evaluate([baseline[r['case_id']] for r in selected]+selected,build['name'])
 qualified=all(q['development_or_validation_performance_pass'] for q in groups.values())
 slacks=[]
 for q in groups.values():
  w=q['worst'];slacks += [(q['heavy_mean_peak_reduction_percent']-5)/5,
   1-w['peak_harm_pct'],(5-w['RMSE_harm_pct'])/5,1-w['current_harm_pct'],(5-w['share_harm_pct'])/5,
   (.05-w['reverse_speed_worsening_deg_s'])/.05,(.01-w['reverse_extra_s'])/.01]
 decision=dict(variant=build['name'],lookahead_s=build['lookahead_s'],peak_prediction_margin=build['peak_prediction_margin'],
               qualified=qualified,minimum_normalized_slack=min(slacks),groups=groups)
 decisions.append(decision);write(P36/('screen_'+build['name']+'.json'),decision)
 progress('SCREEN_VARIANT_DONE',variant=build['name'],qualified=qualified,
          stress_reduction_pct=groups['stress']['heavy_mean_peak_reduction_percent'],
          reverse_worsening_deg_s=groups['stress']['worst']['reverse_speed_worsening_deg_s'])
with (P36/'screen_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
qualified=[q for q in decisions if q['qualified']]
chosen=max(qualified,key=lambda q:(q['minimum_normalized_slack'],-q['lookahead_s'],-q['peak_prediction_margin'])) if qualified else None
frozen();write(P36/'screen_decision.json',dict(utc=utc(),status='DEVELOPMENT_SCREEN_COMPLETE',decisions=decisions,
             selected=chosen,new_independent_units=0,processes=receipts,all_successful_screen_dense_outputs_removed=True))
progress('SCREEN_COMPLETE',selected=None if chosen is None else chosen['variant'])
