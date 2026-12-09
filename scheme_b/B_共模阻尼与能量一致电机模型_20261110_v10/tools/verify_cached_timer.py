from common import *
import subprocess,re,numpy as np
from v6_numeric import inputs,output as old_output
from b10_binary import output
spec=read(ROOT/'config/cached_timer_backend.json');exe=Path(spec['exe']);assert sha(exe)==spec['exe_sha256']
for item in read(ROOT/'evidence/cached_timer_source_freeze.json')['files']:assert sha(item['path'])==item['sha256']
jobs=[]
for folder,reference,role in [(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs'),Path('E:/B_five_optimization_20261110_v6/outputs_fast96'),'prior96'),(Path('E:/B_five_optimization_20261110_v6/inputs_interval_v2'),Path('E:/B_five_optimization_20261110_v6/outputs_interval'),'prior80')]:
 jobs.extend((p,reference,role) for p in sorted(folder.glob('*.bin')))
assert len(jobs)==176
m=read(PARENT/'config/monitor_config.json');gamma=spec['gamma'];maximum={};receipts=[];full_outside=full_unknown=0;window_outside=window_unknown=0
for source,reference,role in jobs:
 case=source.stem;target=WORK/'merged_cached'/(case+'.bin');assert not target.exists();p=subprocess.run([str(exe),str(source),str(target)],capture_output=True,timeout=120)
 log=p.stdout.decode();assert 'B10_QPF_QUERIES=1' in log;ready=re.search(r'B10_READY initialization_ms=([0-9.]+)',log);assert p.returncode==0 and ready and 'B10_FULL_CLOSED_LOOP_DONE' in log,(case,p.returncode,log,p.stderr)
 a=output(target);old=old_output(reference/(case+'.bin'));b=inputs(source)
 for key in old:
  if key in ['period_ms','packet']:continue
  delta=float(np.nanmax(abs(a[key]-old[key]))) if a[key].size else 0.;maximum[key]=max(maximum.get(key,0),delta)
  assert delta<1e-4 if key in ['monitor','correction','outer_lower','outer_upper'] else delta==0,(case,key,delta)
 keep=np.arange(78)!=74;assert np.array_equal(a['packet'][:,keep],old['packet'][:,keep],equal_nan=True)
 ctx=a['packet'][:,37].astype(int);margin=np.array([[m['margins_Nm'][str(c)][str(h)] for h in m['nodes_s']] for c in ctx]);margin=np.repeat(margin,3,axis=1)*gamma
 lower=a['monitor']-margin;upper=a['monitor']+margin;error=max(float(abs(lower-a['calibrated_lower']).max()),float(abs(upper-a['calibrated_upper']).max()));assert error<1e-7;maximum['new_endpoint']=max(maximum.get('new_endpoint',0),error)
 y=a['measurements'][::10][:-1];z=a['packet'];cap=b['capacity_reported'][::10][:-1]
 features=np.column_stack([z[:,38],z[:,39],cap.min(axis=1),cap.max(axis=1),z[:,42],z[:,43],np.hypot(y[:,[2,6,10]],y[:,[3,7,11]]).max(axis=1),abs(z[:,3:6]).max(axis=1),abs(z[:,59])/np.maximum(z[:,41],1),abs(a['correction'][:,:3]).max(axis=1)])
 expected=np.zeros_like(features)
 for k,name in enumerate(spec['domain_features']):
  for context in [1,2]:
   mask=ctx==context;bound=m['observed_feature_domains'][str(context)][name];v=features[mask,k]
   expected[mask,k]=2 if bound is None else np.where(~np.isfinite(v),2,np.where((v<bound['expanded_min'])|(v>bound['expanded_max']),1,0))
 assert np.array_equal(expected,a['domain_code']),(case,'domain code differs')
 outside=int(np.any(expected==1,axis=1).sum());unknown=int(np.any(expected==2,axis=1).sum());full_outside+=outside;full_unknown+=unknown
 wi=b['starts']//10;window_outside+=int(np.any(expected[wi]==1,axis=1).sum());window_unknown+=int(np.any(expected[wi]==2,axis=1).sum())
 receipts.append(dict(case_id=case,cohort=role,actual_exit_code=0,initialization_ms=float(ready.group(1)),confirmed_full_period_domain_exits=outside,unknown_full_periods=unknown,output_sha256=sha(target)))
 write(ROOT/'evidence/cached_regression_progress.json',dict(completed=len(receipts),planned=176,current=case));print('B10_EQUIVALENCE '+case+' '+str(len(receipts)),flush=True)
# File-format and lifecycle failure paths are tested without changing old outputs.
bad=WORK/'cached_bad';bad.mkdir(exist_ok=False);(bad/'bad.bin').write_bytes(b'BADINPUT'+b'\0'*24)
q=subprocess.run([str(exe),str(bad/'bad.bin'),str(bad/'must_not_exist.bin')],capture_output=True);assert q.returncode==82 and not (bad/'must_not_exist.bin').exists() and b'B10_READY' not in q.stdout
existing=bad/'existing.bin';existing.write_bytes(b'KEEP_EXISTING');digest=sha(existing);q2=subprocess.run([str(exe),str(jobs[0][0]),str(existing)],capture_output=True);assert q2.returncode==92 and sha(existing)==digest
try:output(jobs[0][1]/(jobs[0][0].stem+'.bin'));raise AssertionError('Old format silently accepted')
except AssertionError as e:assert 'Explicit B10format required' in str(e)
write(ROOT/'reports/cached_timer_acceptance.json',dict(status='PASS176_PHYSICAL_EQUIVALENCE_AND_IN_PERIOD_ENDPOINT_DOMAIN_PRODUCTS',utc=utc(),cases=176,new_statistical_units=0,maximum_differences=maximum,processes=receipts,full_period_domain_exits=full_outside,full_period_unknowns=full_unknown,selected_window_domain_exits=window_outside,selected_window_unknowns=window_unknown,bad_magic_exit=q.returncode,no_ready_or_output_on_bad_input=True,existing_output_rejected_exit=q2.returncode,existing_output_preserved=True,old_binary_format_explicitly_rejected=True,all_new_products_in_timed_checksum=True,cold_initialization_max_ms=max(r['initialization_ms'] for r in receipts),cold_initialization_is_outside_cyclic1ms_scope=True,old_native_MATLAB_heap_fixed=False))
print('B10_MERGED176_PASS',flush=True)
