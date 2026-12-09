"""Bind explicit nominal passive loss grids into the new full20 predictor."""
from g4_nominal_cache_fullH_v1 import *
from g4_loss_backend import NativeDissipativePlant


def build_nominal_loss_cache(spec,nominal_losses,backend):
    from scipy.linalg import expm
    if len(nominal_losses)!=3:raise ValueError('THREE_NOMINAL_LOSS_MODELS_REQUIRED')
    cache=build_nominal_cache(spec,backend)
    nominal=Plant(spec.motors,spec.rotor_J,spec.b,spec.N,spec.k,spec.c,spec.Jbeta,spec.bbeta,spec.bus_V,
        'NOMINAL_RESOURCES_ONLY',canonical_hash([model_dict(m) for m in spec.motors]),spec.motor_design_id,
        cache['nominal_model_sha256'],'NOMINAL_ONLY','NO_ACTUAL_REALIZATION_INPUT')
    conservative=NativePlant(backend,nominal)
    dissipative=NativeDissipativePlant(backend,nominal,nominal_losses)
    z0=array(spec.operating_state20,(20,));T=[spec.PM_temperature_C]*3;Tw=[spec.winding_temperature_C]*3
    def drag(z):
        zero=np.zeros((3,2));x=z[:14]
        return dissipative.rhs(x,zero,0,T,Tw=Tw)[0]-conservative.rhs(x,zero,0,T,Tw=Tw)[0]
    d0=drag(z0);A=np.asarray(cache['A20']);f0=np.asarray(cache['f0_20']);f0[:14]+=d0
    eps=np.asarray(cache['finite_difference_steps'])
    for j in range(20):
        dz=np.zeros(20);dz[j]=eps[j]
        A[:14,j]+=(drag(z0+dz)-drag(z0-dz))/(2*eps[j])
    B=np.asarray(cache['B20x3']);E=np.asarray(cache['E20'])
    aug=np.zeros((25,25));aug[:20,:20]=A;aug[:20,20:23]=B;aug[:20,23]=E;aug[:20,24]=f0
    Fs=[expm(aug*t) for t in spec.nodes_s]
    cache.update(A20=A.tolist(),f0_20=f0.tolist(),Phi=[F[:20,:20].tolist() for F in Fs],
        Gamma_iqref=[F[:20,20:23].tolist() for F in Fs],Gamma_load=[F[:20,23].tolist() for F in Fs],
        drift=[F[:20,24].tolist() for F in Fs],schema='B_G4_NOMINAL_FULL20_FULL_H_PI_PASSIVE_CACHE_V1',
        nominal_spec_sha256=canonical_hash(spec_dict(spec)),
        passive_loss_specs=[l.to_dict() for l in nominal_losses],
        passive_loss_model_sha256=[canonical_hash(l.to_dict()) for l in nominal_losses],
        passive_losses_enter_nominal_prediction=True,
        passive_losses_scope='Explicit conditional loss grid with low-speed quadratic power law; not physical identification')
    cache['nominal_model_sha256']=canonical_hash(dict(nominal_spec=spec_dict(spec),nominal_losses=cache['passive_loss_specs']))
    cache.pop('content_sha256',None);cache['content_sha256']=canonical_hash(cache)
    return cache


def verify_nominal_loss_cache(cache,spec,nominal_losses,backend):
    data=dict(cache);claimed=data.pop('content_sha256',None)
    if canonical_hash(data)!=claimed:raise ValueError('NOMINAL_CACHE_CONTENT_HASH_MISMATCH')
    expected=canonical_hash(dict(nominal_spec=spec_dict(spec),nominal_losses=[l.to_dict() for l in nominal_losses]))
    if cache['nominal_model_sha256']!=expected:raise ValueError('NOMINAL_LOSS_CACHE_MODEL_BINDING_MISMATCH')
    if cache['backend_sha256']!=backend.sha256:raise ValueError('NOMINAL_CACHE_BACKEND_BINDING_MISMATCH')
    return True
