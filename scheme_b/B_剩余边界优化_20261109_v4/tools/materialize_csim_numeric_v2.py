"""Canonical compact MATsignals; avoid repeated6000xlegacy-struct serialization.
Numeric configurationvalues are restored todouble, reversing MATcompactstorage
types seen by SciPy. Original metadata.mat remains available separately.
"""
from pathlib import Path
import json,hashlib,numpy as np
from scipy.io import loadmat,savemat
from csim_binary import output
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4/csim');out=root/'results/csim_numeric_v2';out.mkdir(exist_ok=False)
def normalize(x):
    if isinstance(x,dict):return {k:normalize(v) for k,v in x.items()}
    if isinstance(x,np.ndarray) and x.dtype.kind in 'iuf':return x.astype(float,copy=False)
    if isinstance(x,(int,float,np.number)) and not isinstance(x,(bool,np.bool_)):return float(x)
    if isinstance(x,list):return [normalize(v) for v in x]
    return x
jobs=json.loads((root/'config/bounded_msvc4_protocol.json').read_text(encoding='utf-8'))['jobs'];manifest=[];timing_max=0;times=[]
for number,job in enumerate(jobs,1):
    case=job['case_id'];a=output(work/'outputs'/(case+'.bin'));meta=loadmat(work/'inputs'/(case+'_metadata.mat'),simplify_cells=True);old=root/('results/fresh_outer_interval_msvc' if job['outer_interval'] else 'results/fresh_monitor_msvc')/(case+'__blade_handoff.mat');base=loadmat(old,simplify_cells=True,variable_names=['r'])['r']
    r=dict(t=np.asarray(base['t'],dtype=float),x=a['x'],beta=a['x'][:,12],beta_dot=a['x'][:,13],beta_ref=np.asarray(base['beta_ref'],dtype=float),tau=a['tau'],Te=a['Te'],Ud=a['voltage'][:,[0,2,4]],Uq=a['voltage'][:,[1,3,5]],iq_ref=a['iq_applied'],iq_ref_requested=a['iq_requested'],ud_cmd=a['raw_voltage'][:,[0,2,4]],uq_cmd=a['raw_voltage'][:,[1,3,5]],voltage_saturated=a['saturated'].astype(bool),energy=a['energy'],sampled_power=a['sampled_power'],measurements=a['measurements'],capacity_true=np.asarray(base['capacity_true'],dtype=float),capacity_reported=np.asarray(base['capacity_reported'],dtype=float),load=np.asarray(base['load'],dtype=float),cfg=normalize(meta['cfg']),controller_packet=a['packet'],monitor_predictions_flat=a['monitor'],monitor_correction_flat=a['correction'],outer_lower_flat=a['outer_lower'],outer_upper_flat=a['outer_upper'],full_numeric_period_ms=a['period_ms'],held_tau=a['held_tau'],held_current_reconstruction_error_V=a['held_current_check'],held_starts=np.asarray(meta['starts'],dtype=float),schema='CSIM_NUMERIC_V2',signal_timing='Stateat t; inputheldonfollowinginterval; terminalstatehasnoinput',constraint_mode='checked_not_enforced',new_statistical_units=0.)
    target=out/(case+'.mat');savemat(target,dict(r=r,cache=normalize(meta['cache']),job=normalize(meta['job'])),do_compression=True,long_field_names=True)
    manifest.append(dict(case_id=case,path=str(target.relative_to(root)),sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size));times.append(a['period_ms'].ravel());timing_max=max(timing_max,float(a['period_ms'].max()))
    (root/'evidence/csim_numeric_v2_progress.json').write_text(json.dumps(dict(completed=number,total=96,case_id=case)),encoding='utf-8');print('CSIM_NUMERIC_MAT',number,case,flush=True)
periods=np.concatenate(times);result=dict(status='CANONICAL_CSIGNAL_MAT96_WRITTEN',tasks=96,artifacts=manifest,physical_simulation_backend='IndependentCclosedloop,recomputed',new_statistical_units=0,numeric_metadata_double_restored=True,
    timing_scope='FullCnumericperiodincludesstate/measurementassembly,controller/monitor/intervalhull,10PIandplantRK4; currentrawreferencevaluespreloaded,notreferenceprofilegeneration; nohardwareWCET',
    recorded_periods=len(periods),all_instance_first_periods_included=True,all_periods_max_ms=timing_max,p99_ms=float(np.quantile(periods,.99)),no_outlier_filter=True)
(root/'reports/csim_numeric_v2_manifest.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in result.items() if k!='artifacts'},indent=2))
