from pathlib import Path
import json,hashlib,csv,datetime,subprocess,numpy as np
from scipy.io import savemat
from csim_binary import output
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4/csim')
def read(rel):return json.loads((root/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for path in ['evidence/csim_full_96_validation_process.json','evidence/csim_verified_full_96_process.json','evidence/csim_input_export_process.json','evidence/csim_readback_v2_1_process.json','evidence/csim_readback_v2_2_process.json','evidence/csim_numeric_v2_materialization_process.json']:assert read(path)['actual_exit_code']==0,path
assert sha(root/'csim/closed_loop_simulator_verified.c')==read('config/csim_verified_timing_protocol.json')['source_sha256']
assert sha(work/'b4_closed_loop_verified.exe')==read('evidence/csim_verified_build.json')['exe_sha256'].lower()
functional=read('reports/csim_verified_full_96_acceptance.json');assert functional['actual_cases']==96 and functional['all_declared_numeric_tolerances_met'] and all(c==0 for c in functional['all_actual_exit_codes'])
jobs=read('config/bounded_msvc4_protocol.json')['jobs'];timings=[];by_case=[];rows=[];maximum_state=np.zeros(14)
for p in functional['processes']:maximum_state=np.maximum(maximum_state,p['numerical_differences']['maximum_state_per_component'])
with (root/'reports/csim_verified_576000_periods.csv').open('w',newline='',encoding='utf-8') as f:
    writer=csv.writer(f);writer.writerow(['case_id','period','full_numeric_period_ms'])
    for job in jobs:
        case=job['case_id'];a=output(work/'outputs_verified'/(case+'.bin'));t=a['period_ms'].ravel();assert len(t)==6000 and np.isfinite(t).all() and np.all(t>=0)
        timings.append(t);by_case.append(dict(case_id=case,period_ms=t));writer.writerows((case,k+1,float(v)) for k,v in enumerate(t));rows.append(dict(case_id=case,p99_ms=float(np.quantile(t,.99)),maximum_ms=float(t.max()),first_period_ms=float(t[0])))
alltime=np.concatenate(timings);savemat(root/'reports/csim_verified_timings.mat',dict(timings=np.array(by_case,dtype=object)),do_compression=True,long_field_names=True)
bad=work/'bad_magic.bin';assert not bad.exists();bad.write_bytes(b'BADINPUT'+b'\0'*24);badout=work/'bad_magic_output.bin';assert not badout.exists();negative=subprocess.run([str(work/'b4_closed_loop_verified.exe'),str(bad),str(badout)],capture_output=True,text=True);assert negative.returncode==82 and not badout.exists()
readbacks=[read(f'evidence/csim_readback_{k}_numeric.json') for k in [1,2]];assert all(r['tasks']==96 for r in readbacks)
for artifact in read('reports/csim_numeric_v2_manifest.json')['artifacts']:assert sha(root/artifact['path'])==artifact['sha256']
result=dict(status='PASS_DECLARED_CLOSED_LOOP_C_BACKEND_WITH_MATLAB_INPUT_AND_TWO_READBACKS',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    fully_recomputed_trajectories=96,all96_C_process_exit_codes_zero=True,controller_updates=576000,current_PI_updates=5760000,holding_window_torque_scalar_checks=functional['held_torque_scalar_checks'],independent_raw_metric_checks=1536,
    maximum_state_difference_per_component=maximum_state.tolist(),maximum_other_differences=functional['maximum_absolute_differences'],
    MATLAB_input_export_exit=0,MATLAB_independent_readback_exits=[0,0],readback_physical_identity_checks=sum(r['physical_identity_checks'] for r in readbacks),
    protected_timing=dict(samples=len(alltime),all96_instance_first_periods_included=True,warmup_periods_excluded=0,p99_ms=float(np.quantile(alltime,.99)),maximum_ms=float(alltime.max()),one_ms_target_met=bool(alltime.max()<=1),outliers_filtered=0,
        scope=read('config/csim_verified_timing_protocol.json')['scope'],numeric_checksum_overhead_included=True,hardware_WCET_certified=False),
    malformed_input_exit_code=negative.returncode,malformed_input_created_no_output=True,new_statistical_units_from_reproduction=0,
    original_MATLAB_native_heap_defect_resolved=False,old_long_and_bounded4_failed_routes_reclassified=False,original_controller_policy_changed=False,real_machine_rating_complete=False,per_case_timing=rows)
target=root/'reports/C仿真生产后端_最终数值验收.json';assert not target.exists();target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='per_case_timing'},indent=2))
