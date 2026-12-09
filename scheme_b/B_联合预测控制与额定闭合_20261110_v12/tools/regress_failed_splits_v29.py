from common import *
import csv,subprocess,numpy as np
from scipy.io import loadmat
from fullalloc_binary import output
from v6_numeric import inputs
from control_metrics import row_from_signals
from evaluate_gates import evaluate
spec=read(ROOT/'evidence/fullalloc_build.json');W=Path(spec['work']);folder=W/'failed_case_regression';folder.mkdir(exist_ok=False);eligible={r['variant'] for r in read(ROOT/'reports/joint_fullalloc_pilot_decisions.json')['decisions'] if r['pilot_eligible']};builds=[r for r in spec['builds'] if r['name'] in eligible];assert builds
jobs=[('F17_V049',WORK/'new_acceptance_v17/V049_calibrated_input.bin',WORK/'inputs_independent_v17/V049_metadata.mat',ROOT/'reports/new_acceptance_metrics.csv','V049'),('F17_S012',WORK/'new_acceptance_v17/S012_calibrated_input.bin',WORK/'inputs_independent_v17/S012_metadata.mat',ROOT/'reports/new_acceptance_metrics.csv','S012'),('F25_S011',WORK/'new_acceptance_v25/S011_calibrated_input.bin',Path('D:/B_fresh_inputs_20261111_v25/S011_metadata.mat'),ROOT/'reports/new_v25_acceptance_metrics.csv','S011')];base=[]
for label,source,meta,summary,case in jobs:
 row=next(r for r in csv.DictReader(summary.open(encoding='utf-8-sig')) if r['variant']=='window_cost' and r['case_id']==case);row=dict(row);row['case_id']=label;row['scenario_class']=3;base.append(row)
rows=[];decisions=[]
for build in builds:
 for label,source,meta,summary,case in jobs:
  b=inputs(source);cfg=loadmat(meta,simplify_cells=True)['cfg'];target=folder/(label+'__'+build['name']+'.bin');p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();r,e=row_from_signals(output(target),b,cfg,label,build['name'],3);rows.append(r);print('OBSERVED_REGRESSION '+label+' '+build['name'],flush=True)
 d=evaluate(base+[r for r in rows if r['variant']==build['name']],build['name']);d['observed_non_degradation_pass']=all(v for k,v in d['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') and d['additional_performance_pass'];d['artificial_class3_only_for_evaluator_no_group_gain_claim']=True;decisions.append(d)
with (ROOT/'reports/fullalloc_failed_case_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
write(ROOT/'reports/fullalloc_failed_case_decisions.json',dict(utc=utc(),status='OBSERVED_FAILURE_REGRESSION_ONLY',decisions=decisions,new_independent_control_units=0,failed_splits_retained=True))
