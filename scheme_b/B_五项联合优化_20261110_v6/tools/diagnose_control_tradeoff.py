from common import *
from v6_numeric import inputs,output
import numpy as np
rows=[]
for case in ['S003','S007','S011','S015','V035','V039','V067']:
 a=output(WORK/'outputs_extension'/(case+'__peak_f0_g50.bin'));b=inputs(WORK/'inputs_observed96'/(case+'.bin'))
 index=np.unravel_index(np.argmax(abs(a['tau'])),a['tau'].shape)[0];mi=min(index//10,5999);p=a['packet'];util=abs(p[:,59])/np.maximum(p[:,41],1)
 row=dict(case_id=case,peak_time_s=float(b['t'][index]),activation_at_peak=float(p[mi,48]),fast_utilization_at_peak=float(util[mi]),raw_error_at_peak_deg=float(p[mi,38]),peak_estimate_at_peak_Nm=float(abs(p[mi,3:6]).max()),activation_mean=float(p[:,48].mean()),maximum_fast_utilization=float(util.max()),point_peak_above48000_but_activation_off_updates=int(np.sum((abs(p[:,21:36]).max(axis=1)>48000)&(p[:,48]<.01))))
 rows.append(row)
write(ROOT/'reports/control_tradeoff_causal_features.json',dict(status='OBSERVED_DEVELOPMENT_DIAGNOSTIC_ONLY',tasks=rows,new_interval80_used=False));print(json.dumps(rows,ensure_ascii=True))
