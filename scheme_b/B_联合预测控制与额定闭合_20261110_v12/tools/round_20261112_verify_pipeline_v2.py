from round_20261112_common import *
import subprocess,numpy as np
from shortdelay_binary import output as actor_output
from round_20261112_pipeline_binary_v2 import output
from v6_numeric import inputs
verify_policy();assert completed_process('round_20261112_acceptance');profile=read(EP/'pipeline_frozen.json')
for q in profile['files']:assert sha(q['path'])==q['sha256']
assert sha(profile['exe'])==profile['sha256'];folder=W/'pipeline_equivalence_v2';folder.mkdir(exist_ok=False);rows=[];processes=[];oldkeys=['x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','monitor','correction','outer_lower','outer_upper','held_tau','held_current_check']
for prefix,count in [('V',80),('S',16)]:
 for i in range(1,count+1):
  storage_guard();case=f'{prefix}{i:03d}';source=W/'acceptance'/(case+'_calibrated_input.bin');target=folder/(case+'.bin');p=subprocess.run([profile['exe'],str(source),str(target)],capture_output=True,timeout=180);processes.append(dict(case=case,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode()));write(EP/'pipeline_processes_partial_v2.json',processes);assert p.returncode==0,processes[-1]
  a=output(target);old=actor_output(W/'acceptance'/(case+'__'+POLICY+'.bin'));assert all(np.array_equal(a[k],old[k],equal_nan=True) for k in oldkeys),case
  keep=[j for j in range(a['packet'].shape[1]) if j!=74];assert np.array_equal(a['packet'][:,keep],old['packet'][:,keep],equal_nan=True)
  b=inputs(source);context=a['packet'][:,37].astype(int)-1;assert set(context)<=set([0,1]);narrowLo=a['monitor']-profile['gamma']*b['tight_margin'][context].repeat(3,axis=1);narrowHi=a['monitor']+profile['gamma']*b['tight_margin'][context].repeat(3,axis=1)
  assert np.array_equal(a['calibrated_lower'],narrowLo) and np.array_equal(a['calibrated_upper'],narrowHi)
  z=a['packet'];y=a['measurements'][::10][:-1];cap=b['capacity_reported'][::10][:-1];features=np.column_stack([z[:,38],z[:,39],cap.min(axis=1),cap.max(axis=1),z[:,42],z[:,43],np.hypot(y[:,[2,6,10]],y[:,[3,7,11]]).max(axis=1),abs(z[:,3:6]).max(axis=1),abs(z[:,59])/np.maximum(z[:,41],1),abs(a['correction'][:,:3]).max(axis=1)])
  lo=np.asarray(profile['domain_min'])[context];hi=np.asarray(profile['domain_max'])[context];domain=np.where(~np.isfinite(features)|~np.isfinite(lo)|~np.isfinite(hi),2,np.where((features<lo)|(features>hi),1,0));assert np.array_equal(a['domain_code'],domain)
  confirmed=np.any(domain==1,axis=1);unknown=np.any(domain==2,axis=1)&~confirmed;narrow_uncovered=0;nodes=0
  for wi,start in enumerate(b['starts']):
   j=int(start)//10;truth=a['held_tau'][[10,50,100,200,300],:,wi];outside=np.maximum(a['calibrated_lower'][j].reshape(5,3)-truth,truth-a['calibrated_upper'][j].reshape(5,3));narrow_uncovered+=int(np.sum(np.any(outside>1e-6,axis=1)));nodes+=5
  rows.append(dict(case=case,exact_actor_physics=True,exact_narrow_formula=True,exact_domain_codes=True,confirmed_outside_periods=int(confirmed.sum()),unknown_periods=int(unknown.sum()),selected_held_nodes=nodes,narrow_uncovered_nodes=narrow_uncovered,output=str(target),sha256=sha(target)));write(EP/'pipeline_progress_v2.json',dict(utc=utc(),completed=len(rows),planned=96,last_case=case));print('ROUND_PIPELINE_EQUIVALENT '+case,flush=True)
write(RP/'pipeline_equivalence_v2.json',dict(utc=utc(),status='PASS96_FULL_PIPELINE_ACTOR_PHYSICS_AND_NEW_DIAGNOSTICS',all_physics_actions_and_new_diagnostics_pass=True,rows=rows,processes=processes,all_actual_exit_codes_zero=True,confirmed_outside_periods=sum(r['confirmed_outside_periods'] for r in rows),unknown_periods=sum(r['unknown_periods'] for r in rows),narrow_uncovered_selected_nodes=sum(r['narrow_uncovered_nodes'] for r in rows),new_statistical_units=0,physical_or_global_safety_certificate=False))
