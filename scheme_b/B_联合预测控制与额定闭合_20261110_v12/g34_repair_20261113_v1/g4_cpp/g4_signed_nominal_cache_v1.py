"""Use the same signed loss hypothesis in the plant and nominal local predictor."""
import numpy as np
from scipy.linalg import expm
from g4_nominal_cache_fullH_v1 import build_nominal_cache, spec_dict
from g4_signed_loss_backend_v1 import NativeSignedLossPlant, array, canonical_hash
from g4_backend import model_dict
from g4_fourway_driver_v2 import Plant


def build_signed_cache(spec, loss_specs, backend):
    cache=build_nominal_cache(spec,backend)
    payload=spec_dict(spec); losses=[s.to_dict() for s in loss_specs]
    bound=canonical_hash(dict(nominal_spec=payload,nominal_losses=losses))
    p=Plant(spec.motors,spec.rotor_J,spec.b,spec.N,spec.k,spec.c,spec.Jbeta,spec.bbeta,spec.bus_V,
        'NOMINAL_ONLY',canonical_hash([model_dict(m) for m in spec.motors]),spec.motor_design_id,bound,
        'NOMINAL_ONLY','NO_ACTUAL_REALIZATION_INPUT')
    signed=NativeSignedLossPlant(backend,p,loss_specs)
    try:
        z=array(spec.operating_state20,(20,)); u=np.zeros((3,2))
        field_T=[spec.PM_temperature_C]*3; winding_T=[spec.winding_temperature_C]*3
        def correction(x):
            drag=signed.rhs(x[:14],u,0.,field_T,Tw=winding_T)[1]['passive_noncopper_drag_Nm']
            dest=np.zeros(20); dest[[1,5,9]]=-np.asarray(drag)/p.rotor_J
            return dest
        f=np.asarray(cache['f0_20'])+correction(z)
        A=np.asarray(cache['A20']); B=np.asarray(cache['B20x3']); E=np.asarray(cache['E20'])
        for k,h in enumerate(cache['finite_difference_steps']):
            d=np.zeros(20);d[k]=h
            A[:,k]+=(correction(z+d)-correction(z-d))/(2*h)
        aug=np.zeros((25,25)); aug[:20,:20]=A; aug[:20,20:23]=B; aug[:20,23]=E; aug[:20,24]=f
        F=[expm(aug*t) for t in spec.nodes_s]
    finally:
        signed.close()
    cache.update(schema='B_G4_NOMINAL_FULL20_FULL_H_SIGNED_PASSIVE_CACHE_V1',A20=A.tolist(),f0_20=f.tolist(),
        Phi=[a[:20,:20].tolist() for a in F],Gamma_iqref=[a[:20,20:23].tolist() for a in F],
        Gamma_load=[a[:20,23].tolist() for a in F],drift=[a[:20,24].tolist() for a in F],
        nominal_spec_sha256=canonical_hash(payload),nominal_model_sha256=bound,
        passive_loss_specs=losses,passive_loss_model_sha256=[canonical_hash(d) for d in losses],
        signed_passive_loss_enters_nominal_prediction=True,passive_losses_enter_nominal_prediction=True,
        formal_G4_cache_accepted=False)
    cache.pop('content_sha256');cache['content_sha256']=canonical_hash(cache)
    return cache
