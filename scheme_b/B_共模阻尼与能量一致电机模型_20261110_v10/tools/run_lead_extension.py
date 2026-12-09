from common import *
import csv,subprocess,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs,output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
assert read(ROOT/'evidence/lead_pilot_v1_process.json')['actual_exit_code']==0
eligible={d['variant'] for d in read(ROOT/'reports/lead_pilot_decisions.json')['decisions'] if d['pilot_per_case_eligible']}
builds=[b for b in read(ROOT/'evidence/lead_build.json')['builds'] if b['name'] in eligible];assert 0<len(builds)<=6
baseline={};retained={};cases=[]
for stage in ['stress','validation']:
 for row in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if row['variant']=='window_cost':baseline[row['case_id']]=row;cases.append(row['case_id'])
  if row['variant']=='blade_handoff':retained[row['case_id']]=row
assert len(cases)==96
write(ROOT/'evidence/lead_extension_freeze.json',dict(utc=utc(),candidate_builds=builds,source_manifest_sha256=sha(ROOT/'evidence/lead_source_freeze.json'),inputs=[dict(case_id=c,sha256=sha(Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(c+'.bin'))) for c in cases],before_extension=True))
rows=[];processes=[]
for case in cases:
 source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');b=inputs(source);meta=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)
 for build in builds:
  name=build['name'];target=WORK/'lead_extension'/(case+'__'+name+'.bin');assert not target.exists();p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180)
  processes.append(dict(case_id=case,variant=name,actual_exit_code=p.returncode,stderr=p.stderr.decode()));assert p.returncode==0,processes[-1]
  a=output(target);row,energy=row_from_signals(a,b,meta['cfg'],case,name,baseline[case]['scenario_class']);rows.append(row)
 write(ROOT/'evidence/lead_extension_progress.json',dict(completed=len(rows),planned=96*len(builds),last_case=case));print('MODAL_EXTENSION '+case+' '+str(len(rows)),flush=True)
decisions=[]
for build in builds:
 name=build['name'];rr=[r for r in rows if r['variant']==name];groups={}
 for prefix,cohort in [('S','stress'),('V','primary')]:
  these=[r for r in rr if r['case_id'].startswith(prefix)];d=evaluate([baseline[r['case_id']] for r in these]+these,name)
  for key in ['completion_confirmed_s','tail_settled_confirmed_s']:
   both=[r for r in these if r[key] is not None]
   d[key+'_mean']=float(np.mean([r[key] for r in both])) if both else None
   d[key+'_baseline_mean']=float(np.mean([float(baseline[r['case_id']][key]) for r in both])) if both else None
   d[key+'_retained_mean']=float(np.mean([float(retained[r['case_id']][key]) for r in both])) if both else None
  groups[cohort]=d
 decisions.append(dict(variant=name,both_original_full_gates_pass=all(d['development_or_validation_performance_pass'] for d in groups.values()),groups=groups))
joint=[d for d in decisions if d['both_original_full_gates_pass']];selected=max(joint,key=lambda d:d['groups']['stress']['heavy_mean_peak_reduction_percent']) if joint else None
with (ROOT/'reports/lead_extension_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/lead_extension_decisions.json',dict(status='ALL_ELIGIBLE_OBSERVED96_COMPLETED',candidate_count=len(builds),changed_trajectories=len(rows),unique_observed_tasks=96,new_independent_control_units=0,decisions=decisions,selected_for_new_calibration=selected,processes=processes,controller_adopted=False))
print('MODAL_EXTENSION_COMPLETE selected='+str(None if selected is None else selected['variant']),flush=True)
