from round_20261112_common import *
import argparse,subprocess,csv,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs
from shortdelay_binary import output
from early_refined_binary import output as baseline_output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['calibration','acceptance']);stage=parser.parse_args().stage
verify_policy();frozen=read(EP/'frozen_policy.json');assert read(RP/'development_decision.json')['joint_pass']
for q in frozen['source_files']:assert sha(q['path'])==q['sha256']
planned=[('K',24,'calibration',3398100)] if stage=='calibration' else [('V',80,'primary',3398200),('S',16,'stress',3398300)]
if stage=='acceptance':calibration=read(EP/'calibration_frozen.json');assert calibration['policy_sha256']==sha(EP/'frozen_policy.json')
folder=W/stage;folder.mkdir(exist_ok=False);inputfolder=W/'inputs';rows=[];processes=[];calmax=np.zeros((2,2,5));windows=[];input_hashes=[];artifacts=[]
write(EP/(stage+'_execution_freeze.json'),dict(utc=utc(),before_outcomes=True,planned=planned,policy_sha256=sha(EP/'frozen_policy.json'),entry_sha256=sha(Path(__file__)),variants=['window_cost',POLICY],metric_evaluator_sha256=sha(OLD/'tools/evaluate_gates.py'),original_gates_and_tolerances_unchanged=True,calibration_rule='max(originalmargin,1.10*maximumheldnodeabsoluteerror+1Nm); diagnosticsonly'))
for prefix,count,cohort,seed in planned:
 for i in range(1,count+1):
  storage_guard();case=f'{prefix}{i:03d}';original=inputfolder/(case+'.bin');meta=loadmat(inputfolder/(case+'_metadata.mat'),simplify_cells=True);cfg=meta['cfg'];job=meta['job'];assert job['base']==seed and cfg['sample']['seed']==seed+i and cfg['measurement']['seed']==seed*1000+i
  source=original
  if stage=='acceptance':
   source=folder/(case+'_calibrated_input.bin');assert not source.exists();raw=bytearray(original.read_bytes());offset=40+31*8+len(meta['cache']['params'])*8+450*8;left=bytes(raw[:offset]);right=bytes(raw[offset+160:]);margins=np.r_[np.asarray(calibration['legacy_margin_Nm']).flatten(order='F'),np.asarray(calibration['complementary_margin_Nm']).flatten(order='F')].astype('<f8').tobytes();assert len(margins)==160;raw[offset:offset+160]=margins;source.write_bytes(raw);assert source.read_bytes()[:offset]==left and source.read_bytes()[offset+160:]==right
  b=inputs(source);input_hashes.append(dict(case=case,cohort=cohort,plant_seed=seed+i,noise_seed=seed*1000+i,original_sha256=sha(original),executed_sha256=sha(source),only_diagnostic_margins_changed=stage=='acceptance'))
  for variant,build in [('window_cost',PLAN['baseline']),(POLICY,PLAN['build'])]:
   assert sha(build['exe'])==build['sha256'];target=folder/(case+'__'+variant+'.bin');assert not target.exists();p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);receipt=dict(case=case,cohort=cohort,variant=variant,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode());processes.append(receipt);write(EP/(stage+'_processes_partial.json'),processes);assert p.returncode==0,receipt
   a=baseline_output(target) if variant=='window_cost' else output(target);row,energy=row_from_signals(a,b,cfg,case,variant,cfg['sample']['class']);row.update(cohort=cohort,plant_seed=seed+i,noise_seed=seed*1000+i);rows.append(row);artifacts.append(dict(case=case,variant=variant,output=str(target),sha256=sha(target)))
   if variant==POLICY:
    total=uncovered=0;outside_max=0.
    for wi,start in enumerate(b['starts']):
     j=int(start)//10;context=int(a['packet'][j,37])-1;assert context in [0,1];truth=a['held_tau'][[10,50,100,200,300],:,wi];legacy=a['packet'][j,21:36].reshape(5,3);comp=a['monitor'][j].reshape(5,3)
     for kind,prediction in enumerate([legacy,comp]):calmax[kind,context]=np.maximum(calmax[kind,context],np.max(abs(truth-prediction),axis=1))
     outside=np.maximum(a['outer_lower'][j].reshape(5,3)-truth,truth-a['outer_upper'][j].reshape(5,3));uncovered+=int(np.sum(np.any(outside>1e-6,axis=1)));outside_max=max(outside_max,float(outside.max()));total+=5
    assert a['held_current_check'].size and a['held_current_check'].max()<1e-7
    assert a['packet'][:,17].max()<1e-4;assert a['packet'][:,67].min()>=-1e-7 and a['packet'][:,67].max()<=b['params'][60]*b['params'][39]+1e-7
    windows.append(dict(case=case,cohort=cohort,nodes=total,uncovered_nodes=uncovered,max_outside_Nm=outside_max,first_current_reconstruction_difference_V=float(a['held_current_check'].max())))
  write(EP/(stage+'_progress.json'),dict(utc=utc(),completed=len(rows),planned=2*sum(q[1] for q in planned),case=case,cohort=cohort));print('ROUND_NEW_'+stage.upper()+' '+case,flush=True)
with (RP/(stage+'_metrics.csv')).open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
if stage=='calibration':
 original=inputs(inputfolder/'K001.bin');legacy=np.maximum(original['legacy_margin'],calmax[0]*1.1+1);comp=np.maximum(original['tight_margin'],calmax[1]*1.1+1)
 write(EP/'calibration_frozen.json',dict(utc=utc(),status='NEW24_POLICY_SPECIFIC_DIAGNOSTIC_CALIBRATION_FROZEN',policy=POLICY,policy_sha256=sha(EP/'frozen_policy.json'),legacy_margin_Nm=legacy.tolist(),complementary_margin_Nm=comp.tolist(),maximum_calibration_absolute_residual_Nm=calmax.tolist(),input_cases=input_hashes,source_metrics_sha256=sha(RP/'calibration_metrics.csv'),actor_or_acceptance_threshold_tuned=False,new_independent_tasks=24,coverage_scope='Empiricalfinitecohort, noglobalphysicalorprobabilityguarantee'))
 decisions=[]
else:decisions=[dict(cohort=cohort,decision=evaluate([r for r in rows if r['cohort']==cohort],POLICY)) for cohort in ['primary','stress']]
verify_policy();write(RP/(stage+'_decision.json'),dict(utc=utc(),status='COMPLETE_NEW24_CALIBRATION' if stage=='calibration' else 'COMPLETE_THIRD_INDEPENDENT_PAIRED80_AND16',policy=POLICY,decisions=decisions,trajectory_joint_pass=None if stage=='calibration' else all(q['decision']['development_or_validation_performance_pass'] for q in decisions),new_independent_tasks=sum(q[1] for q in planned),input_cases=input_hashes,processes=processes,artifacts=artifacts,selected_held_windows=windows,total_selected_held_nodes=sum(q['nodes'] for q in windows),uncovered_selected_held_nodes=sum(q['uncovered_nodes'] for q in windows),controller_adopted=False,full_runtime_acceptance_pending=True));print('ROUND_'+stage.upper()+'_COMPLETE',flush=True)
