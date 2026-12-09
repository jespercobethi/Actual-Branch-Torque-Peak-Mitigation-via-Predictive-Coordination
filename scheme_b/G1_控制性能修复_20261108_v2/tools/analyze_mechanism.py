from pathlib import Path
import json,numpy as np
from scipy.io import loadmat
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
out=[]
for case in [3,7,19,31]:
    split='development_round2' if case<=4 else 'development_extended'
    path=OLD/'results'/split/f'D{case:03}__window_cost.mat'
    r=loadmat(path,simplify_cells=True)['r'];x=r['x'];P=r['cfg']['controller'];p=r['cfg']['plant']
    k,branch=np.unravel_index(abs(r['tau']).argmax(),r['tau'].shape);t=r['t'][k]
    samples=[]
    for shift in [-.05,-.02,0,.02,.05]:
        index=int(np.clip(k+round(shift/.0001),0,len(r['t'])-2));di=r['motion'][index//10]
        samples.append(dict(t_s=float(r['t'][index]),tau_Nm=r['tau'][index].tolist(),U_requested_Nm=np.asarray(di['U_requested']).tolist(),U_real_Nm=(np.asarray(p['N'])*r['Te'][index]).tolist(),tau_estimate_Nm=np.asarray(di['estimated_branch_torque']).tolist(),capacity_report_A=r['capacity_reported'][index].tolist(),beta_error_deg=float((r['beta'][index]-r['beta_ref'][index])*180/np.pi),blade_speed_deg_s=float(r['beta_dot'][index]*180/np.pi),shaft_speed_output_deg_s=(x[index,[1,5,9]]/p['N']*180/np.pi).tolist()))
    row=dict(case=f'D{case:03}',peak_t_s=float(t),branch=int(branch+1),peak_tau_Nm=float(abs(r['tau'][k,branch])),plant_J_ratio=(p['J']/P['J']).tolist(),plant_k_ratio=(p['k']/P['k']).tolist(),plant_c_ratio=(p['c']/P['c']).tolist(),load_schedule=r['cfg']['scenario']['load_schedule'].tolist(),capacity_schedule=r['cfg']['scenario']['capacity_schedule'].tolist(),samples=samples)
    out.append(row)
(ROOT/'reports/observed_mechanism_diagnosis.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=True,indent=2))
