from pathlib import Path
import json,hashlib,numpy as np
from scipy.io import loadmat
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
out=[]
for index in range(1,17):
    pair=[]
    for policy in ['window_cost','blade_handoff']:
        path=OLD/f'results/stress/S{index:03}__{policy}.mat'
        z=loadmat(path,simplify_cells=True);r=z['r'];tau=np.asarray(r['tau']);ix,branch=np.unravel_index(np.abs(tau).argmax(),tau.shape)
        mi=min(ix//10,len(r['motion'])-1);d=r['motion'][mi]
        pair.append(dict(policy=policy,peak_Nm=float(abs(tau[ix,branch])),t_peak_s=float(r['t'][ix]),branch=int(branch+1),
            branch_tau_Nm=tau[ix].tolist(),reference_A=np.asarray(r['iq_ref'])[min(ix,len(r['iq_ref'])-1)].tolist(),
            a=float(d['g1_activation']),b=float(d.get('g1_compensation_blend',0)),
            U_Nm=np.asarray(d['U_requested']).tolist(),raw_error_deg=float(d['w4_raw_error_deg']),
            beta_speed_deg_s=float(d['w4_speed_deg_s']),support_util=float(d['w4_support_utilization']),
            source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    out.append(dict(case=f'S{index:03}',pair=pair,peak_reduction_percent=100*(1-pair[1]['peak_Nm']/pair[0]['peak_Nm'])))
(ROOT/'reports/observed_stress_peak_diagnosis.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
for row in out:
    print(json.dumps(dict(case=row['case'],reduction=row['peak_reduction_percent'],peaks=[(x['t_peak_s'],x['branch'],x['reference_A'],x['a']) for x in row['pair']])))
