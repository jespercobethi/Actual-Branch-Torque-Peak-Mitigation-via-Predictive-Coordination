from v37_validation_common import *
from v37_pipeline_binary import output
verify_policy();accept=read(P36/'acceptance_decision.json');assert accept['trajectory_joint_pass']
profile=read(E36/'pipeline_frozen.json');cal=read(E36/'calibration_frozen.json')
for q in profile['files']:assert sha(q['path'])==q['sha256']
for q in read(E36/'validation_evaluator_frozen.json')['files']:assert sha(q['path'])==q['sha256']
assert sha(profile['exe'])==profile['sha256'];folder=W36/'pipeline';folder.mkdir(exist_ok=False)
keys=['x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','monitor','correction','outer_lower','outer_upper','held_tau','held_current_check']
rows=[];processes=[]
for case in [f'V{i:03d}' for i in range(1,81)]+[f'S{i:03d}' for i in range(1,17)]:
 storage_guard();source=W36/'acceptance'/(case+'_calibrated_input.bin');target=folder/(case+'.bin')
 p=subprocess.run([profile['exe'],str(source),str(target)],capture_output=True,timeout=180)
 process=dict(case=case,actual_exit_code=p.returncode,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'));processes.append(process);assert p.returncode==0,process
 a=output(target);b=inputs(source);old=actor_output(W36/'acceptance'/(case+'__'+POLICY+'.bin'))
 assert all(np.array_equal(a[key],old[key],equal_nan=True) for key in keys),case
 mask=np.arange(80)!=74;assert np.array_equal(a['packet'][:,mask],old['packet'][:,mask],equal_nan=True)
 context=a['packet'][:,37].astype(int)-1;radius=np.asarray(cal['narrow_radius_Nm'])[context].repeat(3,axis=1)
 assert np.array_equal(a['calibrated_lower'],a['monitor']-radius)
 assert np.array_equal(a['calibrated_upper'],a['monitor']+radius)
 domain=domain_codes(a,b,cal);assert np.array_equal(domain,a['domain_code'])
 nodes=misses=outside=0;failures=[]
 for wi,start in enumerate(b['starts']):
  j=int(start)//10;truth=a['held_tau'][[10,50,100,200,300],:,wi]
  excess=np.maximum(a['calibrated_lower'][j].reshape(5,3)-truth,truth-a['calibrated_upper'][j].reshape(5,3))
  outer=np.maximum(a['outer_lower'][j].reshape(5,3)-truth,truth-a['outer_upper'][j].reshape(5,3))
  nodes+=5;misses+=int(np.any(excess>1e-6,axis=1).sum());outside+=int(np.any(outer>1e-6,axis=1).sum())
  for h in np.flatnonzero(np.any(excess>1e-6,axis=1)):
   failures.append(dict(case=case,start_s=float(b['t'][int(start)]),horizon_ms=[1,5,10,20,30][h],maximum_outside_Nm=float(excess[h].max())))
 rows.append(dict(case=case,physics_and_actions_exact=True,narrow_formula_exact=True,domain_codes_exact=True,
     selected_nodes=nodes,narrow_uncovered=misses,outer_uncovered=outside,failures=failures,
     confirmed_outside_periods=int(np.any(domain==1,axis=1).sum()),unknown_periods=int((np.any(domain==2,axis=1)&~np.any(domain==1,axis=1)).sum()),
     output=str(target),sha256=sha(target)))
 write(E36/'pipeline_progress.json',dict(utc=utc(),completed=len(rows),planned=96,last_case=case))
 if len(rows)%12==0:progress('VERIFY_FULL_PIPELINE',completed=len(rows),planned=96)
write(P36/'pipeline_equivalence.json',dict(utc=utc(),status='PASS96_ACTOR_PHYSICS_INTERVALS_AND_DOMAIN_CODES',
      all_physics_actions_and_new_diagnostics_pass=True,rows=rows,processes=processes,
      all_actual_exit_codes_zero=True,selected_nodes=sum(r['selected_nodes'] for r in rows),
      narrow_uncovered_selected_nodes=sum(r['narrow_uncovered'] for r in rows),
      outer_uncovered_selected_nodes=sum(r['outer_uncovered'] for r in rows),
      confirmed_outside_periods=sum(r['confirmed_outside_periods'] for r in rows),unknown_periods=sum(r['unknown_periods'] for r in rows),
      new_statistical_units=0,physical_or_global_safety_certificate=False))
progress('FULL_PIPELINE_VERIFIED',narrow_uncovered=sum(r['narrow_uncovered'] for r in rows),outer_uncovered=sum(r['outer_uncovered'] for r in rows))
