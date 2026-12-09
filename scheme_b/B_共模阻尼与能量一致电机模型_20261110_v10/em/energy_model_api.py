"""Validated electrical flux interface; unsupported torque is explicit."""
from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import ROOT,read
from energy_map import flux,hessian,normalized_coenergy
def evaluate_flux(id_A,iq_A):
 if not np.isfinite([id_A,iq_A]).all() or not (-40<=id_A<=40 and 0<=iq_A<=82):raise ValueError('Outside declared current-map box')
 if np.hypot(id_A,iq_A)>80+1e-10:raise ValueError('Outside80Acontrol-resource disk; wider identification samples are not a rating')
 fit=read(ROOT/'config/frozen_energy_map.json');c=np.asarray(fit['coefficients']);terms=[tuple(t) for t in fit['powers']];i=np.array([[id_A,iq_A]])
 return dict(lambda_Wb=flux(i,c,terms)[0].tolist(),incremental_L_H=hessian(i,c,terms)[0].tolist(),normalized_potential_change_J=float(normalized_coenergy(i,c,terms)[0]),dq_coenergy_change_J=float(1.5*normalized_coenergy(i,c,terms)[0]),
  additive_constant_not_identified=True,torque_validated=False,rotor_angle_scope='Frozen single angle only',material_temperature_scope='Source-library condition; no measured thermal curve',closed_loop_Mf_replaced=False)
def predict_validated_torque(*args,**kwargs):
 raise ValueError('Torque consistency failed3of4newFEApoints. Angle-dependent coenergy/torque remains unvalidated; no validated torque API is exposed.')
