from common import *
import subprocess,csv,time,numpy as np
from scipy.io import loadmat
from csim_binary import output
from independent_validation import raw_metrics
from evaluate_gates import evaluate
spec=read(ROOT/'config/v6_protocol.json')['control'];builds=read(ROOT/'evidence/weights_v9_build.json')['builds'];freeze=read(ROOT/'evidence/weights_v9_source_freeze.json')
assert read(ROOT/'reports/minimax_independent_LP_test.json')['status'].startswith('PASS_')
for item in freeze['files']:assert sha(item['path'])==item['sha256']
baselines={};originals={}
for case in spec['pilot_cases']:
 folder='stress' if case.startswith('S') else 'validation'
 rows=list(csv.DictReader((G1/'results'/folder/'summary.csv').open(encoding='utf-8-sig')))
 baselines[case]=next(r for r in rows if r['case_id']==case and r['variant']=='window_cost')
 z=loadmat(G1/'results'/folder/(case+'__blade_handoff.mat'),simplify_cells=True)['r']
 z.pop('motion');originals[case]=z
inputs=[dict(case_id=c,sha256=sha(WORK/'inputs_development'/(c+'.bin')),metadata_sha256=sha(WORK/'inputs_development'/(c+'_metadata.mat'))) for c in spec['pilot_cases']]
write(ROOT/'evidence/v9_pilot_inputs_freeze.json',dict(utc=utc(),inputs=inputs,before_any_pilot_output=True))
reports=[];rows=[]
for build in builds:
 name=build['name'];cases=[spec['zero_gain_case']] if name=='zero' else spec['pilot_cases']
 assert sha(build['exe'])==build['sha256']
 for case in cases:
  source=WORK/'inputs_development'/(case+'.bin');target=WORK/'v9_pilot_outputs'/(case+'__'+name+'.bin');assert not target.exists()
  start=time.monotonic();p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180)
  receipt=dict(case_id=case,variant=name,actual_exit_code=p.returncode,elapsed_s=time.monotonic()-start,stdout=p.stdout.decode(),stderr=p.stderr.decode(),sha256=sha(target) if target.exists() else None)
  reports.append(receipt);write(ROOT/'evidence/v9_pilot_progress.json',dict(completed=len(reports),last=receipt))
  assert p.returncode==0,receipt
  a=output(target);r=dict(originals[case]);r.update(x=a['x'],tau=a['tau'],Te=a['Te'],energy=a['energy'].ravel(),beta=a['x'][:,12],beta_dot=a['x'][:,13],Ud=a['voltage'][:,[0,2,4]],Uq=a['voltage'][:,[1,3,5]],iq_ref=a['iq_applied'],iq_ref_requested=a['iq_requested'],sampled_power=a['sampled_power'],motion=[dict(fallback=False,U_requested=u[:3]) for u in a['packet']])
  if name=='zero':
   diffs={k:float(abs(a[k].squeeze()-originals[case][k]).max()) for k in ['x','tau','Te','measurements']};assert max(diffs.values())==0,diffs
   write(ROOT/'reports/v9_control_zero_gain_regression.json',dict(status='PASS_EXACT_PHYSICAL_ARRAYS',case=case,actual_exit_code=p.returncode,maximum_differences=diffs))
  metrics,energy=raw_metrics(r);row=dict(baselines[case]);row.update(metrics);row.update(variant=name,numeric_failure_steps=0,candidate_numeric_failures=0);rows.append(row)
  print(f'PILOT {len(reports)}/55 {case} {name} peak={metrics["tau_peak_Nm"]:.3f}',flush=True)
 results=list(baselines.values())+[r for r in rows if r['variant']==name]
 if name!='zero':
  decision=evaluate(results,name)
  percase={k:v for k,v in decision['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5'}
  eligible=all(percase.values()) and decision['additional_performance_pass']
  stress=[r for r in results if r['case_id'].startswith('S')]
  base=np.mean([float(r['tau_peak_Nm']) for r in stress if r['variant']=='window_cost']);new=np.mean([float(r['tau_peak_Nm']) for r in stress if r['variant']==name])
  decision.update(pilot_per_case_eligible=eligible,representative_stress_peak_reduction_percent=100*(1-new/base),representatives_are_not_formal_stress_heavy_subgroup=True)
  write(ROOT/'reports'/('v9_pilot_'+name+'.json'),decision)
write(ROOT/'reports/v9_control_pilot_results.json',dict(status='COMPLETED_OBSERVED_DEVELOPMENT_ONLY',processes=reports,rows=rows,independent_control_units=0,new_controller_adopted=False))
with (ROOT/'reports/v9_control_pilot_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
print('CONTROL_PILOT_COMPLETE',flush=True)
