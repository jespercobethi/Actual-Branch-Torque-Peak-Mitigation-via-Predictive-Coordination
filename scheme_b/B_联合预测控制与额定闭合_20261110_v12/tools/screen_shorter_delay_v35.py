from common import *
import csv,subprocess,numpy as np
from scipy.io import loadmat
from shortdelay_binary import output
from v6_numeric import inputs
from control_metrics import row_from_signals
from evaluate_gates import evaluate
spec=read(ROOT/'evidence/shortdelay_build.json');W=Path(spec['work']);folder=W/'screen';folder.mkdir(exist_ok=False);bases=[];jobs=[]
for stage,prefix,count in [('stress','S',16),('validation','V',80)]:
 summaries={q['case_id']:q for q in csv.DictReader((G1/'results'/stage/'summary.csv').open(encoding='utf-8-sig')) if q['variant']=='window_cost'}
 for case in sorted(summaries):
  if prefix=='V' and case not in ['V039','V067']:continue
  source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');jobs.append((case,'stress' if prefix=='S' else 'primary_pilot',source,source.with_name(case+'_metadata.mat'),summaries[case]))
failed=[('F17_V049',WORK/'new_acceptance_v17/V049_calibrated_input.bin',WORK/'inputs_independent_v17/V049_metadata.mat',ROOT/'reports/new_acceptance_metrics.csv','V049'),('F17_S012',WORK/'new_acceptance_v17/S012_calibrated_input.bin',WORK/'inputs_independent_v17/S012_metadata.mat',ROOT/'reports/new_acceptance_metrics.csv','S012'),('F25_S011',WORK/'new_acceptance_v25/S011_calibrated_input.bin',Path('D:/B_fresh_inputs_20261111_v25/S011_metadata.mat'),ROOT/'reports/new_v25_acceptance_metrics.csv','S011')]
for label,source,meta,summary,case in failed:
 b=next(r for r in csv.DictReader(summary.open(encoding='utf-8-sig')) if r['variant']=='window_cost' and r['case_id']==case);b=dict(b,case_id=label,scenario_class=3);jobs.append((label,'observed_failed',source,meta,b))
assert len(jobs)==21;rows=[];decisions=[]
for build in spec['builds']:
 assert sha(build['exe'])==build['sha256']
 for label,group,source,meta,baseline in jobs:
  b=inputs(source);cfg=loadmat(meta,simplify_cells=True)['cfg'];target=folder/(label+'__'+build['name']+'.bin');p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();r,e=row_from_signals(output(target),b,cfg,label,build['name'],int(baseline['scenario_class']));r['screen_group']=group;rows.append(r)
  write(ROOT/'evidence/shortdelay_screen_progress.json',dict(completed=len(rows),planned=84,variant=build['name'],case=label))
 groups={}
 for group in ['stress','primary_pilot','observed_failed']:
  data=[r for r in rows if r['variant']==build['name'] and r['screen_group']==group];base=[q[4] for q in jobs if q[1]==group];groups[group]=evaluate(base+data,build['name'])
  if group=='observed_failed':groups[group]['regression_pass']=all(v for k,v in groups[group]['primary_existing_gates'].items() if k!='heavy_mean_peak_reduction_at_least_5') and groups[group]['additional_performance_pass'];groups[group]['artificial_class_labels_not_new_heavy_gain_evidence']=True
 qualified=groups['stress']['development_or_validation_performance_pass'] and groups['primary_pilot']['development_or_validation_performance_pass'] and groups['observed_failed']['regression_pass'];slacks=[]
 for group,q in groups.items():
  v=q['worst'];slacks.extend([(1-v['current_harm_pct']),(5-v['RMSE_harm_pct'])/5,(5-v['share_harm_pct'])/5,(.05-v['reverse_speed_worsening_deg_s'])/.05,(.01-v['reverse_extra_s'])/.01]);
  if group!='observed_failed':slacks.append((q['heavy_mean_peak_reduction_percent']-5)/5)
 d=dict(variant=build['name'],qualified=qualified,minimum_normalized_slack=min(slacks),groups=groups);decisions.append(d);write(ROOT/'reports'/('shortdelay_screen_'+build['name']+'.json'),d);print('PREARM_SCREEN '+build['name']+' qualified='+str(qualified)+' stress='+str(groups['stress']['heavy_mean_peak_reduction_percent']),flush=True)
with (ROOT/'reports/shortdelay_screen_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
passed=[d for d in decisions if d['qualified']];selected=max(passed,key=lambda d:d['minimum_normalized_slack']) if passed else None;write(ROOT/'reports/shortdelay_screen_decisions.json',dict(utc=utc(),decisions=decisions,selected=selected,new_independent_control_units=0,maximum_one_old96_extension=True));print('PREARM_SCREEN_COMPLETE selected='+str(None if selected is None else selected['variant']),flush=True)
