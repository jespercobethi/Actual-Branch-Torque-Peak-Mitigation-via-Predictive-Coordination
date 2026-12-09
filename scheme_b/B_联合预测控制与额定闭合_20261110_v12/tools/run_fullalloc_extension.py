from common import *
import csv,subprocess,os,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from fullalloc_binary import output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
pilot=read(ROOT/'reports/joint_fullalloc_pilot_decisions.json');eligible={d['variant'] for d in pilot['decisions'] if d['pilot_eligible']};builds=[b for b in read(ROOT/'evidence/fullalloc_build.json')['builds'] if b['name'] in eligible];regression={q['variant'] for q in read(ROOT/'reports/fullalloc_failed_case_decisions.json')['decisions'] if q['observed_non_degradation_pass']};builds=[q for q in builds if q['name'] in regression];assert builds
folder=Path(read(ROOT/'evidence/fullalloc_build.json')['work'])/'fullalloc_extension';folder.mkdir(exist_ok=False);baseline={};cases=[]
for stage in ['stress','validation']:
 for r in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')):
  if r['variant']=='window_cost':baseline[r['case_id']]=r;cases.append(r['case_id'])
assert len(cases)==96
write(ROOT/'evidence/fullalloc_extension_freeze.json',dict(utc=utc(),builds=builds,before_extension=True,old_observed_cases=cases,source_manifest_sha256=sha(ROOT/'evidence/fullalloc_source_freeze.json')))
rows=[];processes=[]
for case in cases:
 source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');b=inputs(source);cfg=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)['cfg']
 for build in builds:
  name=build['name'];target=folder/(case+'__'+name+'.bin');assert not target.exists();env=dict(os.environ,B12_FAILED_QP_PATH=str(folder/(case+'__'+name+'.failedqp.bin')))
  p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180,env=env);receipt=dict(case=case,variant=name,actual_exit_code=p.returncode,stderr=p.stderr.decode());processes.append(receipt);write(ROOT/'evidence/fullalloc_extension_processes_partial.json',processes);assert p.returncode==0,receipt
  a=output(target);r,e=row_from_signals(a,b,cfg,case,name,baseline[case]['scenario_class']);rows.append(r)
 write(ROOT/'evidence/fullalloc_extension_progress.json',dict(completed=len(rows),planned=96*len(builds),case=case));print('FORCE_EXTENSION '+case+' '+str(len(rows)),flush=True)
decisions=[]
for build in builds:
 name=build['name'];r=[r for r in rows if r['variant']==name];groups={}
 for prefix,cohort in [('S','stress'),('V','primary')]:groups[cohort]=evaluate([baseline[x['case_id']] for x in r if x['case_id'].startswith(prefix)]+[x for x in r if x['case_id'].startswith(prefix)],name)
 decisions.append(dict(variant=name,joint_pass=all(d['development_or_validation_performance_pass'] for d in groups.values()),groups=groups))
def slack(d):
 values=[]
 for cohort in d['groups'].values():
  w=cohort['worst'];values.extend([(cohort['heavy_mean_peak_reduction_percent']-5)/5,(1-w['current_harm_pct']),(5-w['RMSE_harm_pct'])/5,(5-w['share_harm_pct'])/5,(.05-w['reverse_speed_worsening_deg_s'])/.05,(.01-w['reverse_extra_s'])/.01])
 return min(values)
for d in decisions:d['minimum_normalized_slack']=slack(d)
joint=[d for d in decisions if d['joint_pass']];selected=max(joint,key=lambda d:(d['minimum_normalized_slack'],d['groups']['stress']['heavy_mean_peak_reduction_percent'])) if joint else None
with (ROOT/'reports/fullalloc_extension_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/fullalloc_extension_decisions.json',dict(status='ALL_ELIGIBLE_OBSERVED96_COMPLETE',decisions=decisions,selected=selected,processes=processes,new_independent_control_units=0,controller_adopted=False));print('FORCE_EXTENSION_COMPLETE selected='+str(None if selected is None else selected['variant']),flush=True)
