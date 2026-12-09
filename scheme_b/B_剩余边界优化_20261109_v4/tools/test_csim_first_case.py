from pathlib import Path
import json,numpy as np
from scipy.io import loadmat
from csim_binary import output
root=Path(__file__).resolve().parents[1]
actual=output('E:/B_remaining_optimization_20261109_v4/csim/test/W001.bin')
r=loadmat(root/'results/fresh_monitor_msvc/W001__blade_handoff.mat',simplify_cells=True)['r']
checks={key:float(np.nanmax(np.abs(actual[key].squeeze()-np.asarray(r[key])))) for key in ['x','tau','Te','energy','measurements','sampled_power']}
checks['voltage']=float(np.max(abs(actual['voltage']-np.column_stack([r['Ud'][:,0],r['Uq'][:,0],r['Ud'][:,1],r['Uq'][:,1],r['Ud'][:,2],r['Uq'][:,2]]))))
checks['iq_requested']=float(np.max(abs(actual['iq_requested']-r['iq_ref_requested'])))
checks['forecast']=float(np.max(abs(actual['monitor']-np.stack([np.asarray(d['g4_monitor_predictions']).reshape(-1,order='F') for d in r['motion']]))))
checks['held_first_current_reconstruction']=float(actual['held_current_check'].max())
report=dict(status='FIRST_C_CLOSED_LOOP_FUNCTIONAL_COMPARISON',case='W001',maximum_absolute_differences=checks,raw_controller_periods=actual['packet'].shape[0])
(root/'reports/csim_first_case_comparison.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
assert checks['tau']<=.001 and checks['Te']<=.001 and checks['voltage']<=1e-5 and checks['iq_requested']<=1e-5 and checks['forecast']<=.01 and checks['held_first_current_reconstruction']<1e-8
