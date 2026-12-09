from common import *
import csv,subprocess,os,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from jointrecovery_binary import output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
pilot=read(ROOT/'reports/joint_jointrecovery_pilot_decisions.json');eligible={d['variant'] for d in pilot['decisions'] if d['pilot_eligible']};builds=[b for b in read(ROOT/'evidence/jointrecovery_build.json')['builds'] if b['name'] in eligible];builds=[b for b in builds if b['name']==read(ROOT/'config/jointrecovery_extension_selection.json')['selected_variant']];assert len(builds)==1
folder=WORK/'jointrecovery_extension';folder.mkdir(exist_ok=False);baseline={};cases=[]
for stage in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r;cases.append(r['case_id'])
assert len(cases)==96
write(ROOT/'evidence/jointrecovery_extension_freeze.json',dict(utc=utc(),builds=builds,before_extension=True,old_observed_cases=cases,source_manifest_sha256=sha(ROOT/'evidence/jointrecovery_source_freeze.json')))
rows=[];processes=[]
for case in cases:
 source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');b=inputs(source);cfg=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)['cfg']
 for build in builds:
  name=build['name'];target=folder/(case+'__'+name+'.bin');assert not target.exists();env=dict(os.environ,B12_FAILED_QP_PATH=str(folder/(case+'__'+name+'.failedqp.bin')))
  p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180,env=env);receipt=dict(case=case,variant=name,actual_exit_code=p.returncode,stderr=p.stderr.decode());processes.append(receipt);write(ROOT/'evidence/jointrecovery_extension_processes_partial.json',processes);assert p.returncode==0,receipt
  a=output(target);r,e=row_from_signals(a,b,cfg,case,name,baseline[case]['scenario_class']);rows.append(r)
 write(ROOT/'evidence/jointrecovery_extension_progress.json',dict(completed=len(rows),planned=96*len(builds),case=case));print('FORCE_EXTENSION '+case+' '+str(len(rows)),flush=True)
decisions=[]
for build in builds:
 name=build['name'];r=[r for r in rows if r['variant']==name];groups={}
 for prefix,cohort in [('S','stress'),('V','primary')]:groups[cohort]=evaluate([baseline[x['case_id']] for x in r if x['case_id'].startswith(prefix)]+[x for x in r if x['case_id'].startswith(prefix)],name)
 decisions.append(dict(variant=name,joint_pass=all(d['development_or_validation_performance_pass'] for d in groups.values()),groups=groups))
joint=[d for d in decisions if d['joint_pass']];selected=max(joint,key=lambda d:d['groups']['stress']['heavy_mean_peak_reduction_percent']) if joint else None
with (ROOT/'reports/jointrecovery_extension_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/jointrecovery_extension_decisions.json',dict(status='ALL_ELIGIBLE_OBSERVED96_COMPLETE',decisions=decisions,selected=selected,processes=processes,new_independent_control_units=0,controller_adopted=False));print('FORCE_EXTENSION_COMPLETE selected='+str(None if selected is None else selected['variant']),flush=True)
