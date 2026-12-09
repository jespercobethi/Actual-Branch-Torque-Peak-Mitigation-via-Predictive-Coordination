from pathlib import Path
import json,struct,hashlib,numpy as np
from scipy.io import loadmat
from scipy.signal import lfilter
from study_monitor import numeric_parameters,model
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
work=Path('E:/B_remaining_optimization_20261109_v4/runtime');work.mkdir(exist_ok=False)
export=loadmat(ROOT/'evidence/matlab_predictor_export.mat',simplify_cells=True);cache=export['cache'];params=np.asarray(cache['params'],dtype='<f8').ravel();prop=np.asarray(cache['model'],dtype='<f8').ravel()
assert len(params)==81 and len(prop)==450
sources=[(OLD/'results/handoff_probe/D003__blade_handoff.mat',6000),(OLD/'results/handoff_full/D007__blade_handoff.mat',4000)]
fixture=work/'runtime_fixture.bin'
with fixture.open('wb') as f:
    f.write(b'B4RTV001');f.write(struct.pack('<III',len(params),len(prop),len(sources)));params.tofile(f);prop.tofile(f)
    for source,count in sources:
        r=loadmat(source,simplify_cells=True)['r'];P=numeric_parameters(r['cfg']['controller']);ep=numeric_parameters(export['P'])
        for key in ep:
            if isinstance(ep[key],(float,np.ndarray)):assert np.array_equal(np.asarray(P[key]),np.asarray(ep[key])),key
        s=r['cfg']['scenario'];assert 'reference_segments' not in s;inner=10*count;Y=np.asarray(r['measurements'],dtype=float)[:inner];outer=Y[::10]
        tau=np.array([d['estimated_branch_torque'] for d in r['motion'][:count]],dtype=float);pred=np.array([d['b_node_predictions'] for d in r['motion'][:count]],dtype=float).transpose(0,2,1).reshape(count,15)
        elastic=P['k']*(outer[:,[0,4,8]]/P['N']-outer[:,12,None])+P['c']*(outer[:,[1,5,9]]/P['N']-outer[:,13,None]);alpha=np.exp(-P['observer_bandwidth']*.001);lp=np.empty_like(elastic)
        for b in range(3):lp[:,b]=lfilter([1-alpha],[1,-alpha],elastic[:,b],zi=[alpha*elastic[0,b]])[0]
        F=np.asarray(cache['model'])[:165].reshape((15,11),order='F');expected_monitor=pred+((elastic-lp)/P['k'])@F[:,:3].T
        f.write(struct.pack('<I',count));np.array([s['reference_start'],s['reference_duration'],s['reference_amplitude'],float(r['cfg']['plant']['Udc']),float(r['cfg']['numerics']['Ts'])],dtype='<f8').tofile(f)
        values=[Y,np.asarray(r['capacity_reported'])[:inner:10],np.asarray(r['capacity_true'])[:inner],np.asarray(r['t'])[:inner:10],np.asarray(r['iq_ref_requested'])[:inner:10],pred,expected_monitor,np.stack([r['Ud'][:inner],r['Uq'][:inner]],axis=2).reshape(inner,6)]
        for value in values:np.asarray(value,dtype='<f8').ravel(order='C').tofile(f)
plan=dict(status='DECLARED_BEFORE_STANDALONE_RUNTIME_EXECUTION',fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),fixed_equations_source='Unmodified frozen controller/currentPI and frozen monitor C sources; only small array-API shim replaces MATLAB allocation',
    warmup_updates=10000,measured_updates=30000,independent_replay_updates=10000,all_first_periods_included=True,
    targets=dict(p99_ms=.8,max_ms=1.,actor_current_equivalence_A=1e-6,actor_forecast_equivalence_Nm=1e-3,monitor_forecast_equivalence_Nm=1e-3,current_PI_voltage_equivalence_V=1e-7),
    scope='Standalone Windows C controller+monitor+ten chronological currentPI replay. This does not relabel the MATLAB pipeline or prove physical hardware WCET.',no_priority_affinity_changes=True,no_outlier_removal=True,
    source_hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['native/handoff_controller_mex.c','native/handoff_current_mex.c','native/monitor_mex.c','native/handoff_layout.h']})
(ROOT/'config/native_runtime_protocol.json').write_text(json.dumps(plan,indent=2),encoding='utf-8');print('Standalone replay fixture prepared with frozen nominal cache')
