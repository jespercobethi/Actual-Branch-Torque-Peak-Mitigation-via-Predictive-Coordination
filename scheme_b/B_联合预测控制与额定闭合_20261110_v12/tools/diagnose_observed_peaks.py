from common import *
import numpy as np,csv
from v6_numeric import inputs,output
from extended_lead_binary import output as new_output
rows=[]
for case in ['S003','S007','S011','S015','V039','V067']:
 source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');b=inputs(source)
 path=WORK/'extended_lead_extension'/(case+'__extended_f400_p1.bin');a=new_output(path);p=b['params'];loc=np.unravel_index(np.abs(a['tau']).argmax(),a['tau'].shape);k,branch=loc;j=min(k//10,len(a['packet'])-1);packet=a['packet'][j];y=a['measurements'][10*j];N=p[:3];current=np.hypot(y[[2,6,10]],y[[3,7,11]]);cap=b['capacity_reported'][10*j]*N*p[24:27]
 tauelastic=p[6:9]*(y[[0,4,8]]/N-y[12])+p[9:12]*(y[[1,5,9]]/N-y[13]);t0=b['t'][k]
 samples=[]
 for dj in [-30,-20,-10,-5,0,5,10,20,30]:
  v=max(0,min(j+dj,len(a['packet'])-1));z=a['packet'][v];tt=10*v
  samples.append(dict(t=float(b['t'][tt]),load=float(b['load'][tt]),tau=a['tau'][tt].tolist(),U=z[:3].tolist(),credit=float(z[67]),reference=float(b['ref'][tt]),beta_deg=float(a['x'][tt,12]*180/np.pi),vref=float(z[6]),blade_speed=float(a['x'][tt,13]),request=float(z[7]),activation=float(z[48]),lead=z[62:65].tolist()))
 row=dict(case=case,peak_time_s=float(t0),peak_branch=int(branch+1),peak_Nm=float(a['tau'][loc]),U=packet[:3].tolist(),cap=cap.tolist(),current_A=current.tolist(),true_capacity_A=b['capacity_true'][k].tolist(),load_Nm=float(b['load'][k]),filtered_M=float(packet[70]),predictor_M=float(packet[76]),tauhat=packet[3:6].tolist(),elastic=tauelastic.tolist(),true_tau=a['tau'][k].tolist(),credit=packet[67],maxCredit=p[60]*p[39],activation=packet[48],comp_blend=packet[75],predicted_nodes=packet[21:36].reshape(5,3).tolist(),samples=samples);rows.append(row)
 for key in ['peak_time_s','peak_branch','peak_Nm','U','cap','current_A','load_Nm','filtered_M','predictor_M','tauhat','elastic','true_tau','credit','maxCredit']:print(case,key,row[key])
print('nominal parameters',dict(N=p[:3].tolist(),J=p[3:6].tolist(),k=p[6:9].tolist(),c=p[9:12].tolist(),Wo=p[35],Wc=p[36],obsWo=p[37],shapeD=p[66],shapeK=p[67],alphaLoad=p[64],activation_ramp=p[73],utilStart=p[71],utilOff=p[72]))
write(ROOT/'reports/observed_peak_diagnosis_v15.json',dict(utc=utc(),status='OLD_OBSERVED_TRAJECTORIES_ONLY_NOT_ONLINE_INPUTS',rows=rows))
