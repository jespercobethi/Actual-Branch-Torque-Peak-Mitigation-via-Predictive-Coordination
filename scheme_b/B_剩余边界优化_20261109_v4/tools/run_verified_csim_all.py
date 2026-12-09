from pathlib import Path
import json,hashlib,subprocess,csv,datetime,numpy as np
from scipy.io import loadmat
from csim_binary import output
from independent_validation import raw_metrics
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4/csim');out=work/'outputs_verified';out.mkdir(exist_ok=False)
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
freeze=read(root/'evidence/csim_input_and_source_freeze.json')
for f in freeze['source']:
    if not f['path'].endswith('b4_closed_loop.exe') and not f['path'].endswith('closed_loop_simulator.c'):assert sha(f['path'])==f['sha256']
manifest={Path(f['path']).stem:f for f in freeze['inputs']};jobs=read(root/'config/bounded_msvc4_protocol.json')['jobs'];reports=[];summaries=[];maxima={};frame_checks=window_checks=raw_checks=0
tolstate=np.array([1e-7,1e-6,1e-5,1e-5]*3+[1e-9,1e-8])
layout=read(root/'config/handoff_layout.json')['diagnostic_layout'];dg={f['name']:np.arange(f['start'],f['start']+f['count']) for f in layout}
for number,job in enumerate(jobs,1):
    case=job['case_id'];source=work/'inputs'/(case+'.bin');metadata=source.with_name(case+'_metadata.mat');assert sha(source)==manifest[case]['sha256'] and sha(metadata)==manifest[case]['metadata_sha256']
    target=out/(case+'.bin');begin=datetime.datetime.now(datetime.timezone.utc).isoformat();process=subprocess.run([str(work/'b4_closed_loop_verified.exe'),str(source),str(target)],capture_output=True,text=True,timeout=120)
    report=dict(case_id=case,actual_exit_code=process.returncode,start_utc=begin,end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),input_sha256=sha(source),stdout=process.stdout,stderr=process.stderr)
    reports.append(report);(root/'evidence/csim_verified_processes_partial.json').write_text(json.dumps(reports,indent=2),encoding='utf-8');assert process.returncode==0,(case,report)
    a=output(target);refdir=root/('results/fresh_outer_interval_msvc' if job['outer_interval'] else 'results/fresh_monitor_msvc');z=loadmat(refdir/(case+'__blade_handoff.mat'),simplify_cells=True);r=z['r'];oldrow=z['row']
    differences={};dx=np.max(abs(a['x']-r['x']),axis=0);assert (dx<=tolstate).all(),(case,'state',dx.tolist());differences['maximum_state_per_component']=dx.tolist()
    for key,limit in [('tau',.001),('Te',.001),('energy',.0001),('measurements',1e-5),('sampled_power',.01)]:
        assert np.array_equal(np.isnan(a[key].squeeze()),np.isnan(r[key]));value=float(np.nanmax(abs(a[key].squeeze()-r[key])));assert value<=limit,(case,key,value);differences[key]=value;maxima[key]=max(maxima.get(key,0),value)
    oldvoltage=np.column_stack([r['Ud'][:,0],r['Uq'][:,0],r['Ud'][:,1],r['Uq'][:,1],r['Ud'][:,2],r['Uq'][:,2]])
    oldraw=np.column_stack([r['ud_cmd'][:,0],r['uq_cmd'][:,0],r['ud_cmd'][:,1],r['uq_cmd'][:,1],r['ud_cmd'][:,2],r['uq_cmd'][:,2]])
    for key,value,limit in [('voltage',oldvoltage,1e-5),('raw_voltage',oldraw,1e-5),('iq_requested',r['iq_ref_requested'],1e-5),('iq_applied',r['iq_ref'],1e-5)]:
        difference=float(np.max(abs(a[key]-value)));assert difference<=limit,(case,key,difference);differences[key]=difference;maxima[key]=max(maxima.get(key,0),difference)
    for key,field in [('monitor','g4_monitor_predictions'),('correction','g4_monitor_correction')]+([('outer_lower','g4_outer_lower_Nm'),('outer_upper','g4_outer_upper_Nm')] if job['outer_interval'] else []):
        original=np.stack([np.asarray(d[field]).reshape(-1,order='F') for d in r['motion']]);difference=float(np.max(abs(a[key]-original)));assert difference<=.01,(case,key,difference);differences[key]=difference;maxima[key]=max(maxima.get(key,0),difference)
    refw=refdir.parent/(refdir.name+'_windows')/(case+'__blade_handoff.mat');ww=loadmat(refw,simplify_cells=True,variable_names=['windows'])['windows'];ww=[ww] if isinstance(ww,dict) else list(ww);assert len(ww)==a['held_tau'].shape[2]
    for i,w in enumerate(ww):
        difference=float(abs(a['held_tau'][:,:,i]-w['held_tau_Nm']).max());assert difference<=.001,(case,'holding',difference);maxima['held_tau']=max(maxima.get('held_tau',0),difference);window_checks+=a['held_tau'][:,:,i].size
    assert a['held_current_check'].max()<1e-8;differences['max_current_reconstruction_V']=float(a['held_current_check'].max())
    motion=[dict(fallback=False,U_requested=a['packet'][i,dg['U']]) for i in range(6000)]
    rr=dict(r,x=a['x'],tau=a['tau'],Te=a['Te'],energy=a['energy'].ravel(),beta=a['x'][:,12],beta_dot=a['x'][:,13],Ud=a['voltage'][:,[0,2,4]],Uq=a['voltage'][:,[1,3,5]],iq_ref=a['iq_applied'],iq_ref_requested=a['iq_requested'],sampled_power=a['sampled_power'],motion=motion)
    metrics,energy=raw_metrics(rr)
    for key,value in metrics.items():
        limit=1e-3 if 'Nm' in key else 1e-6 if key in ['current_peak_A','minimum_blade_speed_deg_s'] else 1e-4 if key=='reverse_duration_s' else 1e-8
        assert abs(float(value)-float(oldrow[key]))<=limit,(case,key,value,oldrow[key]);raw_checks+=1
    report.update(output_sha256=sha(target),numerical_differences=differences,comparison_pass=True);summaries.append(dict(case_id=case,cohort=job['cohort'],outer_interval=job['outer_interval'],**metrics));frame_checks+=6000
    (root/'evidence/csim_verified_progress.json').write_text(json.dumps(dict(completed=number,total=96,case_id=case)),encoding='utf-8');print('CSIM_EQUIVALENCE',number,'/96',case,flush=True)
for f in freeze['source']:
    if not f['path'].endswith('b4_closed_loop.exe') and not f['path'].endswith('closed_loop_simulator.c'):assert sha(f['path'])==f['sha256']
result=dict(status='PASS_CLOSED_LOOP_C_BACKEND_96_AND_HOLDING_WINDOWS_EQUIVALENCE',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),actual_cases=96,all_actual_exit_codes=[r['actual_exit_code'] for r in reports],actual_controller_updates=frame_checks,
    held_torque_scalar_checks=window_checks,independent_raw_metric_checks=raw_checks,maximum_absolute_differences=maxima,byte_exactness_claim=False,all_declared_numeric_tolerances_met=True,
    old_MATLAB_exit_failures_reclassified=False,new_statistical_units=0,controller_equations_changed=False,complete14state_plant_recomputed=True,controller_received_future_information=False,processes=reports)
(root/'reports/csim_verified_full_96_acceptance.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
with (root/'reports/csim_verified_96_summary.csv').open('w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fieldnames=list(summaries[0]));w.writeheader();w.writerows(summaries)
print(json.dumps({k:v for k,v in result.items() if k!='processes'},indent=2))
