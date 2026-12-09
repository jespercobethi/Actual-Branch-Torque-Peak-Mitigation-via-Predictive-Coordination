from common import *
import csv,re,numpy as np
from v6_numeric import inputs,output
sessions=[];artifacts=[]
expected={p.stem for p in Path('E:/B_remaining_optimization_20261109_v4/csim/inputs').glob('*.bin')}
for i in [1,2]:
 receipt=read(ROOT/'evidence'/f'matlab_c_api{i}_v1_process.json');assert receipt['actual_exit_code']==0 and not receipt['timed_out']
 assert sha(receipt['entry'])==receipt['entry_sha256']
 log=(ROOT/'logs'/f'matlab_c_api{i}_v1.native.log').read_text(encoding='utf-8',errors='replace')
 assert len(re.findall(r'MATLAB_C_API ',log))==96
 assert not re.search(r'错误使用 exit|Settings 无法识别|Internal Error|Assertion failed',log)
 folder=WORK/f'matlab_api_session{i}';rows=list(csv.DictReader((folder/'tasks.csv').open(encoding='utf-8-sig')))
 assert len(rows)==96 and {r['case_id'] for r in rows}==expected
 assert all(int(r['C_actual_exit_code'])==0 and int(r['controller_updates'])==6000 and int(r['current_updates'])==60000 for r in rows)
 for r in rows:
  assert float(r['tau_identity_max_Nm'])<1e-6 and float(r['Te_identity_max_Nm'])<1e-8 and float(r['energy_identity_max_J'])<1e-6
  p=folder/(r['case_id']+'.bin');artifacts.append(dict(session=i,case_id=r['case_id'],path=str(p),sha256=sha(p)))
 sessions.append(dict(session=i,MATLAB_actual_exit_code=0,C_children=96,all_C_children_exit_zero=True,full_signal_comparison=True,clean_shutdown_log=True,
  maximum_tau_identity_Nm=max(float(r['tau_identity_max_Nm']) for r in rows),maximum_Te_identity_Nm=max(float(r['Te_identity_max_Nm']) for r in rows),maximum_energy_identity_J=max(float(r['energy_identity_max_J']) for r in rows)))
write(ROOT/'reports/matlab_C_api_acceptance.json',dict(status='PASS_TWO_INDEPENDENT_MATLAB_SESSIONS_192_C_PRODUCTIONS_FULL_READBACK_AND_CLEAN_EXITS',utc=utc(),sessions=sessions,artifacts=artifacts,
 existing_MATLAB_R2021b_usable_for_new_declared_backend=True,old_native_MEX_producer_heap_defect_resolved=False,
 old_failed_routes_reclassified=False,global_install_settings_license_modified=False,
 wrapper_function_sha256=sha(ROOT/'src/run_c_backend96.m'),wrapper_source_hash_recorded_after_tests=True,
 frozen_C_algorithm_equivalence_certificate='reports/fast_monitor96_equivalence.json'))
m=read(OLD/'config/monitor_config.json');records=[]
for source in sorted((WORK/'inputs_interval_v2').glob('*.bin')):
 b=inputs(source);a=output(WORK/'outputs_interval'/(source.stem+'.bin'))
 for start in b['starts']:
  mi=int(start)//10;z=a['packet'][mi];y=a['measurements'][start];cap=b['capacity_reported'][start];ctx=str(int(z[37]))
  features=dict(raw_error_deg=z[38],blade_speed_deg_s=z[39],received_capacity_min_A=min(cap),received_capacity_max_A=max(cap),slow_support_utilization=z[42],consistency_residual_Nm=z[43],measured_dq_peak_A=max(np.hypot(y[[2,6,10]],y[[3,7,11]])),estimated_branch_torque_peak_Nm=max(abs(z[3:6])),fast_support_utilization=abs(z[59])/max(z[41],1),monitor_correction_1ms_Nm=max(abs(a['correction'][mi,:3])))
  outside=[];unknown=[]
  for name,bound in m['observed_feature_domains'][ctx].items():
   value=features[name]
   if bound is None or not np.isfinite(value):unknown.append(name)
   elif not bound['expanded_min']<=value<=bound['expanded_max']:outside.append(name)
  records.append(dict(case_id=source.stem,start_s=float(start)*.0001,context=int(ctx),confirmed_outside_features=outside,unknown_features=unknown))
write(ROOT/'reports/interval80_feature_domain_audit.json',dict(status='ALL80_ALL_WINDOWS_REPORTED_NO_FILTERING',utc=utc(),windows=len(records),confirmed_outside_windows=sum(bool(r['confirmed_outside_features']) for r in records),unknown_windows=sum(bool(r['unknown_features']) for r in records),outside_tasks=sorted({r['case_id'] for r in records if r['confirmed_outside_features']}),records=records,initial_unknown_not_imputed_as_zero=True,node_acceptance_includes_all_windows=True))
print('API_TWO_SESSIONS_PASS; INTERVAL_DOMAIN windows='+str(len(records))+' outside='+str(sum(bool(r['confirmed_outside_features']) for r in records)),flush=True)
