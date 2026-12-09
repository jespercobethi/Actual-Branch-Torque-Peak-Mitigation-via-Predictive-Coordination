from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from local_angle_energy import basis,evaluate
old=read(OLD/'em/dq_map_receipt.json');base=read(V10/'config/frozen_energy_map.json');pts=old['points'];X=np.array([[p['id_A'],p['iq_A']] for p in pts]);T=np.array([p['torque_Nm'] for p in pts]);c=np.asarray(base['coefficients']);powers=base['powers'];ld=basis(X,powers,1,0)@c;lq=basis(X,powers,0,1)@c;residual=T/1.5-3*(ld*X[:,1]-lq*X[:,0])
protocol=dict(status='BEFORE_NEW_ANGLE_FIELD_OUTCOMES',utc=utc(),model='Psi(i,theta)=Psi0(i)+theta*h(i); lambda=grad_iPsi; Te=1.5*(3*(lambda_d*iq-lambda_q*id)+h)',
 angle_unit='mechanicalradians; rotor synchronous dq axes rotate3*mechanicalangle',angular_potential_degrees=[2,3],fit_data='Only original17dq currents/flux/torque at originalangle; prior4theta0holdouts are observed diagnostic, not fresh tests',
 training_torque_difference_limit='max(.5Nm,.05*abs(FEA))',angle_domain_deg=[-1,1],PD_H_lower_bound=1e-6,
 new_test_points=[[0,80,1],[0,80,-1],[-10,50,.5],[10,50,-.5]],baseline_reproduction=[0,80,0],
 new_flux_relative_limit=.03,new_torque_difference_limit='max(.5Nm,.05*abs(FEA))',not_global_periodic_angle_map=True,real_rating_complete=False)
write(ROOT/'config/local_angle_protocol.json',protocol)
models=[];selected=None
for degree in [2,3]:
 terms=[(a,total-a) for total in range(0,degree+1) for a in range(total,-1,-1)];A=basis(X,terms);w=1/np.maximum(abs(T),5);coef=np.linalg.lstsq(A*w[:,None],residual*w,rcond=None)[0]
 model=dict(base_powers=powers,base_coefficients=c.tolist(),angular_powers=terms,angular_coefficients=coef.tolist(),angle_domain_deg=[-1,1],current_domain_id_A=[-40,40],current_domain_iq_A=[0,82])
 flux,L,pred=evaluate(X,np.zeros(len(X)),model);diff=abs(pred-T);passed=bool(np.all(diff<=np.maximum(.5,.05*abs(T))))
 corners=np.array([[i,q] for i in [-40,40] for q in [0,82]]);min_eig=min(float(np.linalg.eigvalsh(evaluate(corners,np.full(4,a*np.pi/180),model)[1]).min()) for a in [-1,1]);passed &=min_eig>=1e-6
 row=dict(degree=degree,maximum_training_torque_error_Nm=float(diff.max()),maximum_training_relative_error=float((diff/np.maximum(abs(T),.5)).max()),minimum_8corner_eigenvalue_H=min_eig,training_pass=bool(passed),model=model);models.append(row)
 print('ANGLE_ENERGY_FIT '+str(degree)+' maxTorqueError='+str(diff.max())+' minEig='+str(min_eig),flush=True)
 if passed:selected=row;break
write(ROOT/'reports/local_angle_model_development.json',dict(status='DEVELOPMENT_ONLY_LOCAL_ANGLE_EXTENSION',utc=utc(),models=models,selected=selected,no_new_angle_outcomes_observed=True))
if selected:
 selected['model'].update(status='FROZEN_BEFORE_NEW_ANGLE_VALIDATION',utc=utc(),source17_sha256=sha(OLD/'em/dq_map_receipt.json'),source_base_flux_map_sha256=sha(V10/'config/frozen_energy_map.json'),minimum_8corner_eigenvalue_H=selected['minimum_8corner_eigenvalue_H'],not_global_angle_or_temperature_rating=True)
 write(ROOT/'config/frozen_local_angle_model.json',selected['model']);print('LOCAL_ANGLE_MODEL_LOCKED')
