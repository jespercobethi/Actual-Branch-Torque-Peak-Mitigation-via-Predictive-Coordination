from common import *
import subprocess,csv,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs,output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
spec=read(ROOT/'config/v10_protocol.json')['control'];builds=read(ROOT/'evidence/lead_build.json')['builds']
for f in read(ROOT/'evidence/lead_source_freeze.json')['files']:assert sha(f['path'])==f['sha256']
baseline={}
for stage in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r
rows=[];processes=[];decisions=[]
for build in builds:
 name=build['name'];cases=[spec['zero_gain_case']] if build['lead_fraction']==0 else spec['pilot_cases'];assert sha(build['exe'])==build['sha256']
 for case in cases:
  source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');target=WORK/'lead_pilot'/(case+'__'+name+'.bin');assert not target.exists()
  p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);processes.append(dict(case_id=case,variant=name,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode()));assert p.returncode==0,processes[-1]
  a=output(target);b=inputs(source);meta=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True);row,energy=row_from_signals(a,b,meta['cfg'],case,name,baseline[case]['scenario_class']);rows.append(row)
  if build['lead_fraction']==0:
   ref=PARENT/'results'/('outputs_development' if name=='zero_original' else 'v7_pilot_outputs')/(case+'__'+('zero' if name=='zero_original' else 'share_e05_g75')+'.bin');old=output(ref)
   diffs={key:float(np.nanmax(abs(a[key]-old[key]))) for key in ['x','tau','Te','energy','voltage','iq_requested','iq_applied','monitor']};assert max(diffs[k] for k in diffs if k!='monitor')==0 and diffs['monitor']<1e-4,diffs
   write(ROOT/'reports'/('lead_'+name+'_regression.json'),dict(status='PASS_ZERO_ADDITION_EQUIVALENCE',differences=diffs,actual_exit_code=p.returncode))
  write(ROOT/'evidence/lead_pilot_progress.json',dict(completed=len(processes),planned=38,last=processes[-1]));print('MODAL_PILOT '+case+' '+name+' peak='+str(row['tau_peak_Nm']),flush=True)
 if build['lead_fraction']>0:
  selected=[r for r in rows if r['variant']==name];decision=evaluate([baseline[c] for c in spec['pilot_cases']]+selected,name)
  per={k:v for k,v in decision['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
  decision['pilot_per_case_eligible']=all(per.values()) and decision['additional_performance_pass'];decision['stress_representatives_are_not_formal_heavy']=True
  s=[r for r in selected if r['case_id'].startswith('S')];decision['representative_stress_peak_reduction_percent']=100*(1-np.mean([r['tau_peak_Nm'] for r in s])/np.mean([float(baseline[r['case_id']]['tau_peak_Nm']) for r in s]))
  decisions.append(decision);write(ROOT/'reports'/('pilot_'+name+'.json'),decision)
with (ROOT/'reports/lead_pilot_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/lead_pilot_decisions.json',dict(status='COMPLETE_OBSERVED_PILOT',decisions=decisions,processes=processes,new_independent_control_units=0,controller_adopted=False))
print('MODAL_PILOT_COMPLETE',flush=True)
