from common import *
import argparse,subprocess,csv,numpy as np,struct,shutil,time
from scipy.io import loadmat
from v6_numeric import inputs
from final_v25_binary import output
from early_refined_binary import output as baseline_output
from control_metrics import row_from_signals
from evaluate_gates import evaluate
parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['calibration','acceptance']);args=parser.parse_args();stage=args.stage
frozen=read(ROOT/'config/frozen_selected_control_v25.json');candidate=frozen['policy'];build=frozen['build'];baseline=read(ROOT/'evidence/window_cost_build.json');assert read(ROOT/'reports/window_cost_equivalence96.json')['all_pass']
for q in frozen['files']:assert sha(q['path'])==q['sha256'],q
assert sha(build['exe'])==build['sha256'] and sha(baseline['exe'])==baseline['sha256']
planned=[('K',24,'calibration',3397100)] if stage=='calibration' else [('V',80,'primary',3397200),('S',16,'stress',3397300)]
if stage=='acceptance':calibration=read(ROOT/'config/frozen_v25_calibration.json');assert calibration['policy_sha256']==sha(ROOT/'config/frozen_selected_control_v25.json')
folder=Path('D:/B_fresh_calibration_20261111_v25') if stage=='calibration' else WORK/'new_acceptance_v25';folder.mkdir(exist_ok=False);inputfolder=Path('D:/B_fresh_inputs_20261111_v25');rows=[];processes=[];calmax=np.zeros((2,2,5));validation_windows=[];input_hashes=[]
write(ROOT/'config'/('new_v25_'+stage+'_execution_freeze.json'),dict(utc=utc(),before_outcomes=True,planned=planned,policy_sha256=sha(ROOT/'config/frozen_selected_control_v25.json'),baseline_build_sha256=sha(ROOT/'evidence/window_cost_build.json'),entry_sha256=sha(Path(__file__)),variants=['window_cost',candidate],calibration_rule='max(original margin,1.10*maximum held-node absolute residual+1Nm), both contexts and all5nodes; diagnostic only, no actor or gate tuning',acceptance_trajectory_thresholds='Original frozen evaluator, no changes'))
for prefix,count,cohort,seed in planned:
 for i in range(1,count+1):
  case=f'{prefix}{i:03d}';original=inputfolder/(case+'.bin');meta=loadmat(inputfolder/(case+'_metadata.mat'),simplify_cells=True);cfg=meta['cfg'];job=meta['job'];assert job['base']==seed and cfg['sample']['seed']==seed+i and cfg['measurement']['seed']==seed*1000+i
  while stage=='acceptance' and shutil.disk_usage(str(folder.anchor)).free<2.25*2**30:
   write(ROOT/'evidence/new_v25_acceptance_disk_wait.json',dict(utc=utc(),case=case,free_bytes=shutil.disk_usage(str(folder.anchor)).free,status='WAITING_FOR_VERIFIED_LOSSLESS_ARCHIVE_TO_FREE_SPACE',no_controller_or_metric_change=True))
   time.sleep(3)
  source=original
  if stage=='acceptance':
   copied=folder/(case+'_calibrated_input.bin');raw=bytearray(original.read_bytes());offset=40+31*8+len(meta['cache']['params'])*8+450*8
   margins=np.r_[np.asarray(calibration['legacy_margin_Nm']).flatten(order='F'),np.asarray(calibration['complementary_margin_Nm']).flatten(order='F')].astype('<f8').tobytes();assert len(margins)==160;before=bytes(raw[:offset]);after=bytes(raw[offset+160:]);raw[offset:offset+160]=margins;copied.write_bytes(raw);assert copied.read_bytes()[:offset]==before and copied.read_bytes()[offset+160:]==after;source=copied
  b=inputs(source);input_hashes.append(dict(case=case,cohort=cohort,plant_seed=seed+i,noise_seed=seed*1000+i,original_sha256=sha(original),executed_sha256=sha(source),only_diagnostic_margins_replaced=stage=='acceptance'))
  for variant,exe,expected_sha in [('window_cost',baseline['exe'],baseline['sha256']),(candidate,build['exe'],build['sha256'])]:
   assert sha(exe)==expected_sha;target=folder/(case+'__'+variant+'.bin');p=subprocess.run([exe,str(source),str(target)],capture_output=True,timeout=180);receipt=dict(case=case,cohort=cohort,variant=variant,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode());processes.append(receipt);write(ROOT/'evidence'/('new_v25_'+stage+'_processes_partial.json'),processes);assert p.returncode==0,receipt
   a=baseline_output(target) if variant=='window_cost' else output(target);row,energy=row_from_signals(a,b,cfg,case,variant,cfg['sample']['class']);row['cohort']=cohort;row['plant_seed']=seed+i;row['noise_seed']=seed*1000+i;rows.append(row)
   if variant==candidate:
    windows=0;uncovered=0;maxoutside=0.
    for wi,start in enumerate(b['starts']):
     j=int(start)//10;context=int(a['packet'][j,37])-1;assert context in [0,1];truth=a['held_tau'][[10,50,100,200,300],:,wi];legacy=a['packet'][j,21:36].reshape(5,3);complement=a['monitor'][j].reshape(5,3)
     for kind,prediction in enumerate([legacy,complement]):calmax[kind,context]=np.maximum(calmax[kind,context],np.max(abs(truth-prediction),axis=1))
     lower=a['outer_lower'][j].reshape(5,3);upper=a['outer_upper'][j].reshape(5,3);outside=np.maximum(lower-truth,truth-upper);uncovered+=int(np.sum(np.any(outside>1e-6,axis=1)));maxoutside=max(maxoutside,float(outside.max()));windows+=5
    assert float(a['held_current_check'].max())<1e-7
    validation_windows.append(dict(case=case,cohort=cohort,nodes=windows,uncovered_nodes=uncovered,max_outside_Nm=maxoutside,first_current_reconstruction_difference_V=float(a['held_current_check'].max())))
  write(ROOT/'evidence'/('new_v25_'+stage+'_progress.json'),dict(completed=len(rows),planned=2*sum(q[1] for q in planned),case=case,cohort=cohort));print('NEW_CONTROL_DONE '+cohort+' '+case,flush=True)
with (ROOT/'reports'/('new_v25_'+stage+'_metrics.csv')).open('w',encoding='utf-8-sig',newline='') as f:writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
if stage=='calibration':
 original=inputs(inputfolder/'K001.bin');legacy=np.maximum(original['legacy_margin'],calmax[0]*1.1+1);complement=np.maximum(original['tight_margin'],calmax[1]*1.1+1)
 write(ROOT/'config/frozen_v25_calibration.json',dict(utc=utc(),status='POLICY_SPECIFIC_NEW24_DIAGNOSTIC_CALIBRATION_FROZEN',policy=candidate,policy_sha256=sha(ROOT/'config/frozen_selected_control_v25.json'),legacy_margin_Nm=legacy.tolist(),complementary_margin_Nm=complement.tolist(),maximum_calibration_absolute_residual_Nm=calmax.tolist(),input_cases=input_hashes,source_metrics_sha256=sha(ROOT/'reports/new_v25_calibration_metrics.csv'),actor_or_threshold_tuned=False,coverage_claim='Empirical finite calibration, no physical or global guarantee',new_independent_calibration_tasks=24))
 decisions=[]
else:
 decisions=[dict(cohort=cohort,decision=evaluate([r for r in rows if r['cohort']==cohort],candidate)) for cohort in ['primary','stress']]
result=dict(status='COMPLETE_NEW24_CALIBRATION' if stage=='calibration' else 'COMPLETE_NEW_INDEPENDENT_PAIRED80_AND16',utc=utc(),policy=candidate,decisions=decisions,trajectory_joint_pass=bool(decisions) and all(q['decision']['development_or_validation_performance_pass'] for q in decisions),input_cases=input_hashes,processes=processes,selected_held_window_coverage=validation_windows,total_selected_held_nodes=sum(q['nodes'] for q in validation_windows),uncovered_selected_held_nodes=sum(q['uncovered_nodes'] for q in validation_windows),new_independent_tasks=sum(q[1] for q in planned),controller_adopted=False,runtime_acceptance_required=True)
write(ROOT/'reports'/('new_v25_'+stage+'_decisions.json'),result);print('NEW_'+stage.upper()+'_COMPLETE trajectory_joint_pass='+str(result['trajectory_joint_pass']),flush=True)
