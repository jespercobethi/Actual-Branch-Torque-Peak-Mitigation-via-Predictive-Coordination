from common import *
import numpy as np
from credit_binary import output
from v6_numeric import inputs
spec=read(ROOT/'evidence/credit_build.json');W=Path(spec['work']);rows=[]
for case in ['S003','S011']:
 b=inputs(Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin'));times=b['t'][::10][:-1]
 for name in ['credit_d15_r1','credit_d20_r1']:
  a=output(W/'screen'/(case+'__'+name+'.bin'));z=a['packet'];before=(times>=1.8)&(times<2.55);j=int(np.flatnonzero(times>=2.55)[0])-1;k=int(np.argmin(a['x'][:,13]));row=dict(case=case,variant=name,charge_before_step_Nms=float(np.sum(z[before,80])*.001),credit_before_step_Nms=float(z[j,67]),floor_before_step_Nms=float(z[j,81]),minimum_frozen_current_ceiling_A=float(z[j,82]),charge_active_updates=int(np.sum(z[:,80]>1e-6)),reverse_min_time_s=float(b['t'][k]),reverse_min_deg_s=float(a['x'][k,13]*180/np.pi),raw_ref_speed_at2p15=float(b['speed'][2150]),beta_error_before_step_deg=float((b['ref'][j*10]-a['x'][j*10,12])*180/np.pi));rows.append(row);print(row,flush=True)
write(ROOT/'reports/credit_charge_mechanism_diagnosis.json',dict(utc=utc(),observed_development_only=True,rows=rows,limitation='Fixedreservecouldexceedactuallyearnedprecharge; rawreference_derivativezeroafter2.15doesnotmeantrackingtaskcomplete'))
