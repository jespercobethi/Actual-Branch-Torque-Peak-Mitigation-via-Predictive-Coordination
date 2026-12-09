from common import *
import subprocess,csv,numpy as np,time
from scipy.io import loadmat
from v6_numeric import inputs,result,output
from independent_validation import raw_metrics
from evaluate_gates import evaluate
assert read(ROOT/'evidence/export_observed96_v1_process.json')['actual_exit_code']==0
builds=[b for b in read(ROOT/'evidence/weights_v9_build.json')['builds'] if b['name']!='zero' and read(ROOT/'reports'/('v9_pilot_'+b['name']+'.json'))['pilot_per_case_eligible']]
assert 0<len(builds)<=9
folder=WORK/'v9_outputs_extension';folder.mkdir(exist_ok=False)
baseline={};cases=[]
for stage in ['stress','validation']:
 rr=list(csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')))
 for row in rr:
  if row['variant']=='window_cost':baseline[row['case_id']]=row;cases.append(row['case_id'])
assert len(cases)==96
manifest=[]
for case in cases:
 p=WORK/'inputs_observed96'/(case+'.bin');manifest.append(dict(case=case,sha256=sha(p),metadata_sha256=sha(p.with_name(case+'_metadata.mat'))))
write(ROOT/'evidence/v9_control_extension_freeze.json',dict(utc=utc(),inputs=manifest,candidates=builds,before_any_extension_output=True))
rows=[];processes=[]
for case in cases:
 source=WORK/'inputs_observed96'/(case+'.bin');b=inputs(source);meta=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)
 for build in builds:
  name=build['name'];target=folder/(case+'__'+name+'.bin');assert not target.exists();begin=time.monotonic();p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180)
  receipt=dict(case_id=case,variant=name,actual_exit_code=p.returncode,elapsed_s=time.monotonic()-begin,stdout=p.stdout.decode(),stderr=p.stderr.decode());processes.append(receipt);assert p.returncode==0,receipt
  a=output(target);metrics,energy=raw_metrics(result(a,b,meta['cfg']));row=dict(baseline[case]);row.update(metrics,variant=name,numeric_failure_steps=0,candidate_numeric_failures=0);rows.append(row)
  write(ROOT/'evidence/v9_control_extension_progress.json',dict(completed=len(rows),planned=96*len(builds),last=receipt))
 print('EXTENSION '+case+' '+str(len(rows))+'/'+str(96*len(builds)),flush=True)
decisions=[]
for build in builds:
 name=build['name'];r=list(baseline.values())+[r for r in rows if r['variant']==name];groups={}
 for prefix,label in [('S','stress'),('V','primary')]:groups[label]=evaluate([x for x in r if x['case_id'].startswith(prefix)],name)
 decisions.append(dict(variant=name,eligible_both=all(x['development_or_validation_performance_pass'] for x in groups.values()),decisions=groups))
eligible=[d for d in decisions if d['eligible_both']]
selected=max(eligible,key=lambda d:(d['decisions']['stress']['heavy_mean_peak_reduction_percent'],d['decisions']['primary']['heavy_mean_peak_reduction_percent'])) if eligible else None
write(ROOT/'reports/v9_control_extension_decisions.json',dict(status='ALL_ELIGIBLE_OBSERVED_DEVELOPMENT_TRAJECTORIES_COMPLETED',decisions=decisions,selected_for_next_calibration=selected,new_controller_adopted=False,new_independent_control_validation=False,processes=processes))
with (ROOT/'reports/v9_control_extension_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('EXTENSION_COMPLETE selected='+str(None if selected is None else selected['variant']),flush=True)
