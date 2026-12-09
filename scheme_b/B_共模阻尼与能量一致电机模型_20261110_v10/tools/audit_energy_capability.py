from common import *
import sys,numpy as np
sys.path.insert(0,str(ROOT/'em'))
from energy_model_api import evaluate_flux,predict_validated_torque
from energy_map import flux,powers,derivative_matrix,hessian
actual=read(ROOT/'em/energy_holdout_receipt.json');fit=read(ROOT/'config/frozen_energy_map.json');assert actual['status']=='ALL4_INDEPENDENT_FEA_POINTS_SOLVED_CLOSED_REOPENED' and actual['map_unchanged'] and actual['source_unchanged']
assert sha(ROOT/'config/frozen_energy_map.json')==actual['map_sha256']
rows=[]
for p in actual['points']:
 v=evaluate_flux(p['id_A'],p['iq_A']);assert abs(np.asarray(v['lambda_Wb'])-p['lambda_prediction_Wb']).max()<1e-12
 F=np.asarray(p['lambda_actual_Wb']);tf=4.5*(F[0]*p['iq_A']-F[1]*p['id_A']);difference=abs(tf-p['torque_FEA_Nm']);limit=max(.5,.05*abs(p['torque_FEA_Nm']))
 rows.append(dict(point=p['point'],id_A=p['id_A'],iq_A=p['iq_A'],flux_relative_error=p['flux_vector_relative_error'],torque_FEA_Nm=p['torque_FEA_Nm'],torque_from_FEA_flux_Nm=float(tf),torque_from_fitted_flux_Nm=p['torque_model_Nm'],torque_from_FEA_flux_difference_Nm=float(difference),allowed_torque_difference_Nm=limit,formula_even_with_exact_FEA_flux_pass=bool(difference<=limit)))
blocked=False
try:predict_validated_torque(0,80)
except ValueError:blocked=True
assert blocked
outside=False
try:evaluate_flux(40,80)
except ValueError:outside=True
assert outside
# Diagnostic only: an affine symmetric map fitted to the SAME17development points.
# Added after observing holdouts; do not relabel as preregistered independent comparison.
old=read(OLD/'em/dq_map_receipt.json');X=np.array([[p['id_A'],p['iq_A']] for p in old['points']]);Y=np.array([[p['lambda_d_Wb'],p['lambda_q_Wb']] for p in old['points']]);terms=powers(2);A=np.vstack([derivative_matrix(X,terms,1,0),derivative_matrix(X,terms,0,1)]);c=np.linalg.lstsq(A,np.r_[Y[:,0],Y[:,1]],rcond=None)[0]
tests=np.array([[p['id_A'],p['iq_A']] for p in actual['points']]);prediction=flux(tests,c,terms);Ytest=np.array([p['lambda_actual_Wb'] for p in actual['points']]);affine_error=np.linalg.norm(prediction-Ytest,axis=1)/np.maximum(np.linalg.norm(Ytest,axis=1),.05)
write(ROOT/'reports/energy_capability_audit.json',dict(status='FLUX_ACCEPTED_TORQUE_CAPABILITY_EXPLICITLY_BLOCKED',utc=utc(),prospective_holdout_points=4,flux_validation_pass=actual['flux_validation_pass'],maximum_flux_relative_error=max(p['flux_vector_relative_error'] for p in actual['points']),torque_consistency_failed_points=sum(not p['torque_consistency_pass'] for p in actual['points']),exact_FEA_flux_torque_formula_failures=sum(not r['formula_even_with_exact_FEA_flux_pass'] for r in rows),diagnostic=rows,
 inference='Even substituting native FEA flux into the ideal dq torque formula leaves failures; improving current-to-flux fit alone does not establish the missing rotor-angle/harmonic torque dependence',
 unsupported_torque_call_blocked=blocked,above80A_control_resource_call_blocked=outside,
 affine_diagnostic=dict(added_after_holdout_outcomes=True,not_a_preregistered_comparison=True,fit_uses_original17_only=True,holdout_relative_flux_errors=affine_error.tolist(),maximum_relative_error=float(affine_error.max()),symmetric_inductance_eigenvalues_H=np.linalg.eigvalsh(hessian([[0,0]],c,terms)[0]).tolist()),
 real_rating_complete=False,original_Mf_unchanged=True))
print('ENERGY_CAPABILITY_AUDIT flux_pass; torque_blocked; exact_FEA_flux_formula_failures='+str(sum(not r['formula_even_with_exact_FEA_flux_pass'] for r in rows)),flush=True)
