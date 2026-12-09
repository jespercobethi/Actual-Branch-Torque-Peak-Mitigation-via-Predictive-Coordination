from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from energy_map import powers,derivative_matrix,flux,hessian,bernstein_matrices,normalized_coenergy
from scipy.optimize import minimize
spec=read(ROOT/'config/v10_protocol.json')['magnetic'];data=read(OLD/'em/dq_map_receipt.json');points=data['points'];X=np.array([[p['id_A'],p['iq_A']] for p in points]);Y=np.array([[p['lambda_d_Wb'],p['lambda_q_Wb']] for p in points]);norm=np.maximum(np.linalg.norm(Y,axis=1),.05)
write(ROOT/'config/energy_fit_details.json',dict(utc=utc(),current_scale_A=80,normalized_potential='Psi=80*sum(c_ab*(id/80)^a*(iq/80)^b); lambda=gradient(Psi); physical dq coenergy=1.5*Psi',
 Hessian_certificate='All nine degree(2,2) Bernstein coefficient matrices positive definite is sufficient for every convex-combination Hessian on[-40,40]x[0,82]',
 minimum_eigenvalue_H=1e-6,numeric_constraint_tolerance_H=1e-10,objective='Flux-vector-relative weighted least squares; no torque fitting',
 no_formal_interval_arithmetic_or_full_physical_map_certification=True))
results=[];selected=None
for degree in spec['polynomial_degrees']:
 terms=powers(degree);A=np.vstack([derivative_matrix(X,terms,1,0)/norm[:,None],derivative_matrix(X,terms,0,1)/norm[:,None]]);b=np.r_[Y[:,0]/norm,Y[:,1]/norm]
 c0=np.zeros(len(terms));c0[terms.index((1,0))]=Y[np.argmin(np.linalg.norm(X,axis=1)),0];c0[terms.index((2,0))]=.04;c0[terms.index((0,2))]=.08
 minimum=spec['incremental_eigenvalue_lower_bound_H']
 def fun(c):r=A@c-b;return .5*r@r
 def jac(c):return A.T@(A@c-b)
 def constraints(c):return (np.linalg.eigvalsh(bernstein_matrices(c,terms))[:,0]-minimum)/.001
 solved=minimize(fun,c0,jac=jac,constraints=[dict(type='ineq',fun=constraints)],method='SLSQP',options=dict(maxiter=2000,ftol=1e-13))
 prediction=flux(X,solved.x,terms);relative=np.linalg.norm(prediction-Y,axis=1)/norm;coefficient=bernstein_matrices(solved.x,terms);eig=np.linalg.eigvalsh(coefficient)
 passed=bool(solved.success and eig.min()>=minimum-1e-10 and relative.max()<=.03 and np.sqrt(np.mean(relative**2))<=.01)
 row=dict(degree=degree,optimizer_success=bool(solved.success),optimizer_message=str(solved.message),iterations=int(solved.nit),maximum_flux_vector_relative_error=float(relative.max()),RMS_flux_vector_relative_error=float(np.sqrt(np.mean(relative**2))),minimum_Bernstein_eigenvalue_H=float(eig.min()),development_pass=passed,coefficients=solved.x.tolist(),powers=terms,Bernstein_matrices_H=coefficient.tolist(),predicted_flux_Wb=prediction.tolist(),relative_errors=relative.tolist())
 results.append(row);print('ENERGY_FIT '+str(degree)+' max='+str(relative.max())+' rms='+str(np.sqrt(np.mean(relative**2)))+' minL='+str(eig.min()),flush=True)
 if passed:selected=row;break
report=dict(status='DEVELOPMENT_FIT_COMPLETE',utc=utc(),source_data_sha256=sha(OLD/'em/dq_map_receipt.json'),points=len(points),models=results,selected=selected,new_Maxwell_outcomes_observed=False,original_Mf_parameters_replaced=False,real_motor_rating_complete=False)
write(ROOT/'reports/energy_fit_development.json',report)
if selected:
 c=np.asarray(selected['coefficients']);terms=[tuple(p) for p in selected['powers']];tests=np.array(spec['independent_Maxwell_dq_points_A']);p=flux(tests,c,terms);h=1e-4;numeric=[]
 for direction in np.eye(2):numeric.append((normalized_coenergy(tests+h*direction,c,terms)-normalized_coenergy(tests-h*direction,c,terms))/(2*h))
 difference=float(abs(np.asarray(numeric).T-p).max());assert difference<1e-7
 locked=dict(status='LOCKED_BEFORE_NEW_MAXWELL_POINTS',utc=utc(),degree=selected['degree'],powers=selected['powers'],coefficients=selected['coefficients'],domain=spec,minimum_Bernstein_eigenvalue_H=selected['minimum_Bernstein_eigenvalue_H'],finite_difference_gradient_difference_Wb=difference,predicted_holdout_flux_Wb=p.tolist(),original_Mf_unchanged=True)
 target=ROOT/'config/frozen_energy_map.json';assert not target.exists();write(target,locked);print('ENERGY_MAP_LOCKED',flush=True)
