from v36_common import *
from scipy.io import loadmat
import numpy as np
from v6_numeric import inputs
from v36_binary import output
from control_metrics import row_from_signals
from evaluate_gates import evaluate

def jobs_all():
 jobs=[]
 for stage in ['stress','validation']:
  for r in csv_rows(G1/'results'/stage/'summary.csv'):
   if r['variant']!='window_cost':continue
   case=r['case_id'];folder=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')
   jobs.append(dict(case=case,group='old_'+stage,source=str(folder/(case+'.bin')),
                    metadata=str(folder/(case+'_metadata.mat')),baseline=r))
 for r in csv_rows(ROOT/'reports/round_20261112_r1/acceptance_metrics.csv'):
  if r['variant']!='window_cost':continue
  case=r['case_id'];jobs.append(dict(case=case,group='r1_stress' if case.startswith('S') else 'r1_primary',
       source=str(OLDROUND/'acceptance'/(case+'_calibrated_input.bin')),
       metadata=str(OLDROUND/'inputs'/(case+'_metadata.mat')),baseline=r))
 assert len(jobs)==192
 return jobs

def screen_jobs():
 return [j for j in jobs_all() if j['group']=='r1_stress' or
         j['group']=='r1_primary' and j['case'] in protocol()['screening_primary_cases']]

def run_case(build,job,stage,retain=False):
 storage_guard();target=W36/'temporary'/(stage+'__'+job['group']+'__'+job['case']+'__'+build['name']+'.bin')
 assert not target.exists();assert sha(build['exe'])==build['sha256']
 begin=time.monotonic();p=subprocess.run([build['exe'],job['source'],str(target)],capture_output=True,timeout=180)
 receipt=dict(case=job['case'],group=job['group'],variant=build['name'],actual_exit_code=p.returncode,
              elapsed_s=time.monotonic()-begin,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
 assert p.returncode==0,receipt
 a=output(target);b=inputs(job['source']);cfg=loadmat(job['metadata'],simplify_cells=True)['cfg']
 row,energy=row_from_signals(a,b,cfg,job['case'],build['name'],int(float(job['baseline']['scenario_class'])))
 row['group']=job['group'];receipt.update(output_sha256=sha(target),input_sha256=sha(job['source']))
 assert a['packet'][:,16].max()<1e-4 and a['packet'][:,17].max()<1e-4
 assert a['held_current_check'].size==b['nw']
 if b['nw']:assert a['held_current_check'].max()<1e-7
 receipt['held_windows_checked']=int(b['nw'])
 if retain:receipt['retained_output']=str(target)
 else:target.unlink();receipt['disposable_output_removed_after_metrics']=True
 return row,receipt

def decisions_for(rows,jobs,name):
 groups={}
 for group in sorted({j['group'] for j in jobs}):
  candidates=[r for r in rows if r['variant']==name and r['group']==group]
  base={j['case']:j['baseline'] for j in jobs if j['group']==group}
  groups[group]=evaluate([base[r['case_id']] for r in candidates]+candidates,name)
 return groups

def minimum_slack(groups):
 slacks=[]
 for q in groups.values():
  w=q['worst'];slacks += [(q['heavy_mean_peak_reduction_percent']-5)/5,
   1-w['peak_harm_pct'],(5-w['RMSE_harm_pct'])/5,1-w['current_harm_pct'],(5-w['share_harm_pct'])/5,
   (.05-w['reverse_speed_worsening_deg_s'])/.05,(.01-w['reverse_extra_s'])/.01]
 return min(slacks)

def save_rows(path,rows):
 with Path(path).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
