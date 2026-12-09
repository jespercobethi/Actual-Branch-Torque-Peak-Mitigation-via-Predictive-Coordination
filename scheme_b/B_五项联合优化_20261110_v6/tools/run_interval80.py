from common import *
import subprocess,csv,numpy as np
from scipy.io import loadmat
from v6_numeric import inputs,result,forecasts,output
from independent_validation import raw_metrics
assert read(ROOT/'evidence/export_interval_v2_process.json')['actual_exit_code']==0
cal=read(ROOT/'config/calibrated_interval.json');gamma=cal['gamma'];spec=read(ROOT/'config/v6_protocol.json')['intervals'];m=read(OLD/'config/monitor_config.json')
files=sorted((WORK/'inputs_interval_v2').glob('*.bin'));assert len(files)==80
exe=Path('E:/B_remaining_optimization_20261109_v4/csim/b4_closed_loop_verified.exe');assert sha(exe).lower()==read(OLD/'evidence/csim_verified_build.json')['exe_sha256'].lower()
sourcefiles=[Path(__file__),ROOT/'tools/v6_numeric.py',ROOT/'config/calibrated_interval.json',ROOT/'config/v6_protocol.json',exe]
write(ROOT/'evidence/interval80_source_and_input_freeze.json',dict(utc=utc(),source=[dict(path=str(p),sha256=sha(p)) for p in sourcefiles],inputs=[dict(path=str(p),sha256=sha(p),metadata_sha256=sha(p.with_name(p.stem+'_metadata.mat'))) for p in files],new_outcomes_observed=False))
node_rows=[];tasks=[];processes=[];max_reconstruction=0.;count=0
for source in files:
 case=source.stem;target=WORK/'outputs_interval'/(case+'.bin');assert not target.exists();p=subprocess.run([str(exe),str(source),str(target)],capture_output=True,timeout=120)
 receipt=dict(case_id=case,actual_exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode(),sha256=sha(target) if target.exists() else None);processes.append(receipt);assert p.returncode==0,receipt
 b=inputs(source);a=output(target);meta=loadmat(source.with_name(case+'_metadata.mat'),simplify_cells=True);metrics,energy=raw_metrics(result(a,b,meta['cfg']))
 legacy,point=forecasts(a,b);difference=float(abs(point-a['monitor']).max());max_reconstruction=max(max_reconstruction,difference);assert difference<1e-4,(case,difference)
 assert float(a['held_current_check'].max())<1e-8
 mi=b['starts']//10;ctx=a['packet'][mi,37].astype(int);actual=a['held_tau'][np.rint(np.asarray(m['nodes_s'])/.0001).astype(int)].transpose(2,0,1);forecast=a['monitor'][mi].reshape(-1,5,3);old=legacy[mi].reshape(-1,5,3)
 initial_unknown=0
 for wi,start in enumerate(b['starts']):
  if not np.isfinite(a['packet'][mi[wi],43]):initial_unknown+=1
  for j,h in enumerate(m['nodes_s']):
   margin=gamma*m['margins_Nm'][str(ctx[wi])][str(h)];legacy_margin=m['expanded_legacy_margins_Nm'][str(ctx[wi])][str(h)];new_error=actual[wi,j]-forecast[wi,j];old_error=actual[wi,j]-old[wi,j]
   row=dict(case_id=case,cohort=meta['job']['cohort'],start_s=float(start)*.0001,node_s=h,context=int(ctx[wi]),miss=bool(np.any(abs(new_error)>margin+.02)),new_full_width_Nm=2*margin,expanded_legacy_full_width_Nm=2*legacy_margin,new_squared_error=float(np.mean(new_error**2)),legacy_squared_error=float(np.mean(old_error**2)))
   for k in range(3):row[f'actual_{k+1}_Nm']=actual[wi,j,k];row[f'lower_{k+1}_Nm']=forecast[wi,j,k]-margin;row[f'upper_{k+1}_Nm']=forecast[wi,j,k]+margin
   node_rows.append(row)
 tasks.append(dict(case_id=case,cohort=meta['job']['cohort'],metrics=metrics,initial_consistency_unknown_windows=initial_unknown,windows=len(mi),maximum_prediction_reconstruction_Nm=difference))
 write(ROOT/'evidence/interval80_progress.json',dict(completed=len(tasks),planned=80,last=receipt));print('INTERVAL80 '+case+' '+str(len(tasks))+'/80',flush=True)
summaries=[]
for cohort in ['random','stress','all']:
 rows=[r for r in node_rows if cohort=='all' or r['cohort']==cohort];tt=[t for t in tasks if cohort=='all' or t['cohort']==cohort]
 oldrms=float(np.sqrt(np.mean([r['legacy_squared_error'] for r in rows])));newrms=float(np.sqrt(np.mean([r['new_squared_error'] for r in rows])));width=float(np.mean([r['new_full_width_Nm'] for r in rows]));oldwidth=float(np.mean([r['expanded_legacy_full_width_Nm'] for r in rows]))
 summaries.append(dict(cohort=cohort,unique_tasks=len(tt),node_rows=len(rows),missed_node_rows=sum(r['miss'] for r in rows),point_RMS_reduction_percent=100*(1-newrms/oldrms),new_RMS_Nm=newrms,legacy_RMS_Nm=oldrms,new_full_width_Nm=width,legacy_full_width_Nm=oldwidth,width_reduction_percent=100*(1-width/oldwidth),completion_count=sum(t['metrics']['completion_observed'] for t in tt),tail_settled_count=sum(t['metrics']['tail_settled_observed'] for t in tt),physical_failure_count=sum(t['metrics']['failure'] for t in tt),unknown_initial_windows=sum(t['initial_consistency_unknown_windows'] for t in tt)))
allrows=summaries[-1]
write(ROOT/'reports/interval80_acceptance.json',dict(status='ALL80_NEW_INDEPENDENT_INTERVAL_TASKS_AUDITED',utc=utc(),gamma_frozen=gamma,summaries=summaries,empirical_zero_miss_and_narrower_width_pass=allrows['missed_node_rows']==0 and allrows['width_reduction_percent']>0,maximum_forecast_reconstruction_Nm=max_reconstruction,tasks=tasks,processes=processes,continuous_or_probability_safety_certified=False,new_independent_control_validation=False))
with (ROOT/'reports/interval80_node_rows.csv').open('w',encoding='utf-8-sig',newline='') as f:w=csv.DictWriter(f,fieldnames=list(node_rows[0]));w.writeheader();w.writerows(node_rows)
print('INTERVAL80_COMPLETE '+json.dumps(allrows),flush=True)
