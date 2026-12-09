from round_20261112_common import *
import subprocess,csv,numpy as np
from scipy.io import loadmat
from shortdelay_binary import output
from v6_numeric import inputs
from control_metrics import row_from_signals
from evaluate_gates import evaluate
verify_policy();storage_guard();folder=W/'development_extension';folder.mkdir(exist_ok=False)
rows=[q for q in csv.DictReader((ROOT/'reports/shortdelay_screen_metrics.csv').open(encoding='utf-8-sig')) if q['variant']==POLICY and q['screen_group'] in ['stress','primary_pilot']];assert len(rows)==18;cached={q['case_id'] for q in rows};baseline={};cohort={}
for group in ['stress','validation']:
 for row in csv.DictReader((G1/'results'/group/'summary.csv').open(encoding='utf-8-sig')):
  if row['variant']=='window_cost':baseline[row['case_id']]=row;cohort[row['case_id']]=group
assert len(baseline)==96;receipts=[];artifacts=[]
for case in sorted(cached):
 p=Path(PLAN['screen_folder'])/(case+'__'+POLICY+'.bin');assert p.exists();artifacts.append(dict(case=case,output=str(p),sha256=sha(p),reused_observed_screen=True))
write(EP/'development_extension_freeze.json',dict(utc=utc(),before_new_outputs=True,policy=POLICY,cached_cases=sorted(cached),new_cases=sorted(set(baseline)-cached),source_manifest_sha256=sha(PLAN['policy_source_freeze']),evaluator_sha256=sha(OLD/'tools/evaluate_gates.py')))
for case in sorted(set(baseline)-cached):
 storage_guard();source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');b=inputs(source);cfg=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True)['cfg'];target=folder/(case+'__'+POLICY+'.bin');assert not target.exists()
 p=subprocess.run([PLAN['build']['exe'],str(source),str(target)],capture_output=True,timeout=180);receipt=dict(case=case,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode());receipts.append(receipt);write(EP/'development_processes_partial.json',receipts);assert p.returncode==0,receipt
 a=output(target);row,energy=row_from_signals(a,b,cfg,case,POLICY,int(baseline[case]['scenario_class']));row['screen_group']='old_primary_extension';rows.append(row);artifacts.append(dict(case=case,output=str(target),sha256=sha(target),input_sha256=sha(source),reused_observed_screen=False))
 write(EP/'development_progress.json',dict(utc=utc(),completed_new=len(receipts),planned_new=78,total_cached_and_new=len(rows),last_case=case));print('ROUND_OLD_PRIMARY '+case+' '+str(len(receipts))+'/78',flush=True)
assert len(rows)==96 and len(receipts)==78;decisions={group:evaluate([baseline[q['case_id']] for q in rows if cohort[q['case_id']]==group]+[q for q in rows if cohort[q['case_id']]==group],POLICY) for group in ['stress','validation']};joint=all(q['development_or_validation_performance_pass'] for q in decisions.values())
with (RP/'development_metrics.csv').open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
verify_policy();write(RP/'development_decision.json',dict(utc=utc(),status='COMPLETE_ALL_OLD96_DEVELOPMENT',policy=POLICY,joint_pass=joint,groups=decisions,new_executions=78,reused_screen=18,new_independent_units=0,artifacts=artifacts,processes=receipts,independent_seeds_opened=False,controller_adopted=False));print('ROUND_DEVELOPMENT_COMPLETE joint_pass='+str(joint),flush=True)
