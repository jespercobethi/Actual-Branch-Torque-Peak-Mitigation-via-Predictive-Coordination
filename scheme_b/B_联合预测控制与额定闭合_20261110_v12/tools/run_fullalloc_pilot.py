from common import *
import subprocess,os,csv,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs,output as previous_output
from fullalloc_binary import output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
for item in read(ROOT/'evidence/fullalloc_source_freeze.json')['files']:assert sha(item['path'])==item['sha256']
spec=read(ROOT/'config/v12_protocol.json')['control'];builds=read(ROOT/'evidence/fullalloc_build.json')['builds'];baseline={}
for group in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/group/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r
rows=[];processes=[];decisions=[]
for build in builds:
 name=build['name'];cases=['S001'] if not build['enabled'] else spec['pilot_cases']
 for case in cases:
  source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');target=Path('C:/Users/xuan1/Documents/B_G1_full_allocation_20261111_v29/fullalloc_pilot')/(case+'__'+name+'.bin');assert not target.exists()
  env=dict(os.environ,B12_FAILED_QP_PATH=str(Path('C:/Users/xuan1/Documents/B_G1_full_allocation_20261111_v29/fullalloc_pilot')/(case+'__'+name+'.failedqp.bin')))
  p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180,env=env);receipt=dict(case_id=case,variant=name,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode());processes.append(receipt)
  write(ROOT/'evidence/fullalloc_pilot_progress.json',dict(completed=len(processes),planned=24,last=receipt));write(ROOT/'evidence/fullalloc_processes_partial.json',processes);assert p.returncode==0,receipt
  a=output(target);b=inputs(source);cfg=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)['cfg'];row,energy=row_from_signals(a,b,cfg,case,name,baseline[case]['scenario_class']);row['force_updates']=int(np.sum(np.any(a['packet'][:,62:65]!=0,axis=1)));row['lead_delta_peak_Nm']=float(abs(a['packet'][:,62:65]).max());rows.append(row)
  if not build['enabled']:
   old=previous_output(Path('E:/B_commonmode_energy_model_20261110_v10/lead_pilot')/(case+'__lead_f1000_p1.bin'));diff={k:float(np.nanmax(abs(a[k]-old[k]))) for k in ['x','tau','Te','energy','voltage','iq_requested','iq_applied','monitor']};assert max(diff.values())==0,diff
   write(ROOT/'reports/fullalloc_off_equivalence.json',dict(status='PASS_EXACT_BASE_LEAD_FIRST_ACTION_PHYSICS',case=case,differences=diff,extra_diagnostics_versioned=True))
  print('JOINT_PILOT '+case+' '+name+' peak='+str(row['tau_peak_Nm'])+' qp_updates='+str(row['force_updates']),flush=True)
 if build['enabled']:
  candidate=[r for r in rows if r['variant']==name];d=evaluate([baseline[c] for c in spec['pilot_cases']]+candidate,name)
  d['pilot_eligible']=all(v for k,v in d['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') and d['additional_performance_pass'];d['stress_representatives_not_formal_heavy']=True
  s=[r for r in candidate if r['case_id'].startswith('S')];d['representative_stress_gain_percent']=100*(1-np.mean([r['tau_peak_Nm'] for r in s])/np.mean([float(baseline[r['case_id']]['tau_peak_Nm']) for r in s]));decisions.append(d);write(ROOT/'reports'/('fullalloc_pilot_'+name+'.json'),d)
with (ROOT/'reports/joint_fullalloc_pilot_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/joint_fullalloc_pilot_decisions.json',dict(status='ALL3_JOINTRECOVERY_POLICIES_OBSERVED_PILOT_COMPLETE',decisions=decisions,processes=processes,new_independent_control_units=0,controller_adopted=False))
print('JOINT_PILOT_COMPLETE',flush=True)
