from pathlib import Path
from scipy.io import loadmat
import numpy as np
from study_monitor import model
ROOT=Path(__file__).resolve().parents[1];z=loadmat(ROOT/'evidence/matlab_predictor_export.mat',simplify_cells=True)
P=z['P'];m=z['model'];hs=[.001,.005,.01,.02,.03];models=model(P,hs)
A,B,E,Ct=model(P,hs,True)
for key,value in [('A',A),('B',B),('E',E),('Ct',Ct)]:
    expected=np.asarray(m[key]).reshape(value.shape);where=np.argwhere(abs(value-expected)>1e-9);print(key,'diff',[(i.tolist(),float(value[tuple(i)]),float(expected[tuple(i)])) for i in where][:20])
for j,(F,B,E) in enumerate(models):
    expectedF=m['Ct']@m['Phi'][:,:,j];expectedB=m['Ct']@m['Gamma'][:,:,j];expectedE=m['Ct']@m['GammaLoad'][:,j]
    print(j,'F',abs(F-expectedF).max(),'B',abs(B-expectedB).max(),'E',abs(E-expectedE).max())
y=z['y'];d=z['di'];tau=d['estimated_branch_torque'];rel=y['omega']/P['N']-y['beta_dot']
Ua=P['N']*1.5*P['p']*(P['psi']*y['iq']+(P['Ld']-P['Lq'])*y['id']*y['iq'])
x=np.r_[y['beta']+(tau-P['c']*rel)/P['k'],y['beta'],y['omega']/P['N'],y['beta_dot'],Ua]
print('X diff',x-z['x0'])
for j,(F,B,E) in enumerate(models):
    value=F@x+B@d['U_requested']+E*d['g1_predictor_load_Nm'];print(j,value-d['b_node_predictions'][:,j])
