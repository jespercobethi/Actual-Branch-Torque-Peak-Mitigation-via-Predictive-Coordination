from common import *
import csv,subprocess,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from recoverymargin_binary import output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
pilot=read(ROOT/'reports/joint_recoverymargin_pilot_decisions.json');eligible={q['variant'] for q in pilot['decisions'] if q['pilot_eligible']};builds=[q for q in read(ROOT/'evidence/recoverymargin_build.json')['builds'] if q['name'] in eligible];assert builds
folder=WORK/'v17_counterexamples_recoverymargin';folder.mkdir(exist_ok=False);baselines=[r for r in csv.DictReader((ROOT/'reports/new_acceptance_metrics.csv').open(encoding='utf-8-sig')) if r['variant']=='window_cost' and r['case_id'] in ['V049','S012']];rows=[];decisions=[]
write(ROOT/'config/recoverymargin_counterexample_regression_freeze.json',dict(utc=utc(),before_outputs=True,observed_failed_cases=['V049','S012'],never_an_independent_validation=True,builds=builds,original_failure_sha256=sha(ROOT/'reports/new_acceptance_decisions.json')))
for build in builds:
 for case in ['V049','S012']:
  source=WORK/'new_acceptance_v17'/(case+'_calibrated_input.bin');b=inputs(source);cfg=loadmat(WORK/'inputs_independent_v17'/(case+'_metadata.mat'),simplify_cells=True)['cfg'];target=folder/(case+'__'+build['name']+'.bin');p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();r,e=row_from_signals(output(target),b,cfg,case,build['name'],cfg['sample']['class']);rows.append(r);print('COUNTEREXAMPLE_REGRESSION '+case+' '+build['name'],flush=True)
 # Both cases are not class3: use original nondegradation evaluator with a
 # duplicate temporary class label only to enable its descriptive peak field.
 temp=[]
 for r in baselines+[r for r in rows if r['variant']==build['name']]:q=dict(r);q['scenario_class']=3;temp.append(q)
 d=evaluate(temp,build['name']);d['regression_only_non_degradation_pass']=all(v for k,v in d['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') and d['additional_performance_pass'];d['temporary_class_label_only_for_evaluator_no_heavy_gain_claim']=True;decisions.append(d)
with (ROOT/'reports/recoverymargin_counterexample_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/recoverymargin_counterexample_decisions.json',dict(utc=utc(),status='OBSERVED_FAILED_CASE_REGRESSION_ONLY',decisions=decisions,new_independent_tasks=0,original_V17_failure_retained=True))
