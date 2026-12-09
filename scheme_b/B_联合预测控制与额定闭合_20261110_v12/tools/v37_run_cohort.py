from v37_validation_common import *
from early_refined_binary import output as baseline_output
from shortdelay_binary import output as old_output
import argparse
parser=argparse.ArgumentParser();parser.add_argument('stage',choices=['calibration','acceptance']);stage=parser.parse_args().stage
frozen=verify_policy();assert read(ROOT/'evidence'/f'v37_export_{stage}_process.json')['actual_exit_code']==0
folder=W36/stage;folder.mkdir(exist_ok=False)
planned=[('K',24,'calibration',3399100)] if stage=='calibration' else [('V',80,'primary',3399200),('S',16,'stress',3399300)]
if stage=='acceptance':cal=read(E36/'calibration_frozen.json');assert cal['policy_sha256']==sha(E36/'frozen_policy.json')
write(E36/(stage+'_start.json'),dict(utc=utc(),before_outcomes=True,planned=planned,policy=POLICY,
      frozen_policy_sha256=sha(E36/'frozen_policy.json'),metric_evaluator_sha256=sha(OLD/'tools/evaluate_gates.py'),
      all_original_gates_unchanged=True,source_sha256=sha(Path(__file__)),cohort_used_after_this_run=True))
rows=[];receipts=[];artifacts=[];input_records=[];coverage=[]
maxima=np.zeros((2,2,5));domain_lo=np.full((2,10),np.inf);domain_hi=np.full((2,10),-np.inf)
if stage=='calibration':
 # Earlier round is observed development now, never relabelled independent.
 for case in [f'V{i:03d}' for i in range(1,81)]+[f'S{i:03d}' for i in range(1,17)]:
  a=old_output(OLDROUND/'acceptance'/(case+'__shortdelay_s900.bin'));b=inputs(OLDROUND/'acceptance'/(case+'_calibrated_input.bin'))
  m,lo,hi=collect(a,b);maxima=np.maximum(maxima,m);domain_lo=np.minimum(domain_lo,lo);domain_hi=np.maximum(domain_hi,hi)
 write(E36/'observed_round1_diagnostic_training.json',dict(utc=utc(),scope='Previously observed round1 only; actor was previous shortdelay_s900, diagnostic predictor and features unchanged',
       maximum_residual_Nm=maxima.tolist(),feature_min=domain_lo.tolist(),feature_max=domain_hi.tolist(),new_independent_units=0))
for prefix,count,cohort,seed in planned:
 for i in range(1,count+1):
  storage_guard();case=f'{prefix}{i:03d}';original=W36/'inputs'/(case+'.bin');source=original
  meta=loadmat(W36/'inputs'/(case+'_metadata.mat'),simplify_cells=True);cfg=meta['cfg'];job=meta['job']
  assert job['base']==seed and cfg['sample']['seed']==seed+i and cfg['measurement']['seed']==seed*1000+i
  if stage=='acceptance':
   source=folder/(case+'_calibrated_input.bin');assert not source.exists();raw=bytearray(original.read_bytes())
   offset=40+31*8+len(meta['cache']['params'])*8+450*8;left=bytes(raw[:offset]);right=bytes(raw[offset+160:])
   patch=np.r_[np.asarray(cal['legacy_margin_Nm']).flatten(order='F'),np.asarray(cal['complementary_margin_Nm']).flatten(order='F')].astype('<f8').tobytes()
   assert len(patch)==160;raw[offset:offset+160]=patch;source.write_bytes(raw)
   assert source.read_bytes()[:offset]==left and source.read_bytes()[offset+160:]==right
  b=inputs(source);input_records.append(dict(case=case,cohort=cohort,plant_seed=seed+i,noise_seed=seed*1000+i,
       original_sha256=sha(original),executed_sha256=sha(source),only_diagnostic_margins_changed=stage=='acceptance'))
  for variant,build in [('window_cost',VALIDATION['baseline']),(POLICY,VALIDATION['build'])]:
   assert sha(build['exe'])==build['sha256'];target=folder/(case+'__'+variant+'.bin');assert not target.exists()
   p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180)
   receipt=dict(case=case,cohort=cohort,variant=variant,actual_exit_code=p.returncode,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'))
   receipts.append(receipt);write(E36/(stage+'_processes_partial.json'),receipts);assert p.returncode==0,receipt
   a=baseline_output(target) if variant=='window_cost' else actor_output(target)
   row,energy=row_from_signals(a,b,cfg,case,variant,cfg['sample']['class']);row.update(cohort=cohort,plant_seed=seed+i,noise_seed=seed*1000+i);rows.append(row)
   artifacts.append(dict(case=case,variant=variant,output=str(target),sha256=sha(target)))
   if variant!=POLICY:continue
   assert a['held_current_check'].size==b['nw'] and b['nw']>0 and a['held_current_check'].max()<1e-7
   assert a['packet'][:,16].max()<1e-4 and a['packet'][:,17].max()<1e-4
   if stage=='calibration':
    m,lo,hi=collect(a,b);maxima=np.maximum(maxima,m);domain_lo=np.minimum(domain_lo,lo);domain_hi=np.maximum(domain_hi,hi)
   else:
    domain=domain_codes(a,b,cal);r=np.asarray(cal['narrow_radius_Nm']);misses=[];nodes=0;outside=0;narrow_ratio=[]
    for wi,start in enumerate(b['starts']):
     j=int(start)//10;c=int(a['packet'][j,37])-1;truth=a['held_tau'][[10,50,100,200,300],:,wi];center=a['monitor'][j].reshape(5,3)
     narrow_lower=center-r[c,:,None];narrow_upper=center+r[c,:,None]
     excess=np.maximum(narrow_lower-truth,truth-narrow_upper)
     outer_excess=np.maximum(a['outer_lower'][j].reshape(5,3)-truth,truth-a['outer_upper'][j].reshape(5,3))
     outside+=int(np.sum(np.any(outer_excess>1e-6,axis=1)));nodes+=5
     width=a['outer_upper'][j].reshape(5,3)-a['outer_lower'][j].reshape(5,3)
     narrow_ratio.extend((2*r[c,:,None]/width).ravel().tolist())
     scope='outside' if np.any(domain[j]==1) else 'unknown' if np.any(domain[j]==2) else 'within'
     for h in np.flatnonzero(np.any(excess>1e-6,axis=1)):
      misses.append(dict(case=case,start_s=float(b['t'][int(start)]),horizon_ms=[1,5,10,20,30][h],scope=scope,maximum_outside_Nm=float(excess[h].max())))
    assert max(narrow_ratio)<1
    coverage.append(dict(case=case,cohort=cohort,nodes=nodes,outer_uncovered_nodes=outside,narrow_uncovered_nodes=len(misses),
         narrow_maximum_width_ratio=max(narrow_ratio),narrow_mean_width_ratio=float(np.mean(narrow_ratio)),misses=misses,
         confirmed_domain_exit_periods=int(np.any(domain==1,axis=1).sum()),
         unknown_periods=int((np.any(domain==2,axis=1)&~np.any(domain==1,axis=1)).sum())))
  progress('NEW_'+stage.upper(),completed_cases=len(input_records),planned=sum(x[1] for x in planned),case=case,cohort=cohort)
with (P36/(stage+'_metrics.csv')).open('w',encoding='utf-8-sig',newline='') as f:
 writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
if stage=='calibration':
 original=inputs(W36/'inputs/K001.bin');radius=1.20*maxima[1]+5
 legacy=np.maximum(original['legacy_margin'],1.35*maxima[0]+10)
 complementary=np.maximum.reduce([original['tight_margin'],1.35*maxima[1]+10,radius/.88])
 floors=np.asarray(VALIDATION['domain_floors']);pad=.1*(domain_hi-domain_lo)+floors
 assert np.isfinite(domain_lo).all() and np.isfinite(domain_hi).all() and np.all(radius<complementary)
 write(E36/'calibration_frozen.json',dict(utc=utc(),status='NEW24_AND_PREVIOUS_OBSERVED_DIAGNOSTICS_FROZEN_BEFORE_NEW80_16',
       policy=POLICY,policy_sha256=sha(E36/'frozen_policy.json'),legacy_margin_Nm=legacy.tolist(),
       complementary_margin_Nm=complementary.tolist(),narrow_radius_Nm=radius.tolist(),
       maximum_training_absolute_residual_Nm=maxima.tolist(),domain_min=(domain_lo-pad).tolist(),domain_max=(domain_hi+pad).tolist(),
       actor_or_acceptance_threshold_tuned=False,new_calibration_tasks=24,previous_observed_tasks=96,
       nominal_diagnostic_only=True,physical_global_or_probability_guarantee=False,
       domain_codes=dict(within=0,outside=1,unknown=2),input_cases=input_records))
 decisions=[]
else:decisions=[dict(cohort=cohort,decision=evaluate([r for r in rows if r['cohort']==cohort],POLICY)) for cohort in ['primary','stress']]
verify_policy();write(P36/(stage+'_decision.json'),dict(utc=utc(),status='CALIBRATION_COMPLETE' if stage=='calibration' else 'FOURTH_NEW_INDEPENDENT80_AND16_COMPLETE',
      policy=POLICY,trajectory_joint_pass=None if stage=='calibration' else all(q['decision']['development_or_validation_performance_pass'] for q in decisions),
      decisions=decisions,input_cases=input_records,processes=receipts,artifacts=artifacts,coverage=coverage,
      outer_uncovered_nodes=sum(q['outer_uncovered_nodes'] for q in coverage),narrow_uncovered_nodes=sum(q['narrow_uncovered_nodes'] for q in coverage),
      selected_nodes=sum(q['nodes'] for q in coverage),new_independent_units=sum(x[1] for x in planned),
      actor_or_gate_tuned_after_freeze=False,controller_adopted=False,software_acceptance_pending=True))
progress(stage.upper()+'_COMPLETE',trajectory_joint_pass=None if stage=='calibration' else all(q['decision']['development_or_validation_performance_pass'] for q in decisions),
         narrow_uncovered_nodes=sum(q['narrow_uncovered_nodes'] for q in coverage))
