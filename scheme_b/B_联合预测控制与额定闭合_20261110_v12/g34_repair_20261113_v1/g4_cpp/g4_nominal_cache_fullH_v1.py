"""New motor-bound 20-state nominal tangent cache; never consumes actual Plant.

This is an explicit local predictor candidate, not a conversion of old 450 Mf
entries and not accepted for formal G4 by its successful construction alone.
State contains all 14 physical states and six current-PI integrals. Nonlinear
nominal lambda/H/Ftheta enters the linearization. No true/future task data is an
input. The tangent omits voltage saturation and is valid locally only.
"""
from g4_backend import *
from dataclasses import dataclass
from g4_fourway_driver_v2 import Plant


@dataclass(frozen=True)
class NominalSpec:
    motor_design_id: str
    motors: tuple
    rotor_J: tuple
    b: tuple
    N: tuple
    k: tuple
    c: tuple
    Jbeta: float
    bbeta: float
    bus_V: float
    winding_temperature_C: float
    PM_temperature_C: float
    kp: tuple
    ki: tuple
    operating_state20: tuple
    operating_iq_reference3: tuple
    operating_load_Nm: float
    nodes_s: tuple
    PI_gain_rule: str="full_H_nominal_current_state"


def spec_dict(spec):
    return {name:([model_dict(m) for m in spec.motors] if name=='motors' else getattr(spec,name))
            for name in spec.__dataclass_fields__}


def build_nominal_cache(spec,backend):
    from scipy.linalg import expm
    if len(spec.motors)!=3:raise ValueError('THREE_NOMINAL_MAPS_REQUIRED')
    times=array(spec.nodes_s)
    if times.shape!=(5,) or np.any(times<=0) or np.any(np.diff(times)<=0):raise ValueError('FIVE_ORDERED_PREDICTION_NODES_REQUIRED')
    payload=spec_dict(spec)
    nominal_hash=canonical_hash(payload)
    nominal=Plant(spec.motors,spec.rotor_J,spec.b,spec.N,spec.k,spec.c,spec.Jbeta,spec.bbeta,spec.bus_V,
                  'NOMINAL_RESOURCES_ONLY',canonical_hash(payload['motors']),spec.motor_design_id,
                  nominal_hash,'NOMINAL_SIMULATION_ONLY','NO_ACTUAL_REALIZATION_INPUT')
    plant=NativePlant(backend,nominal)
    maps=plant.maps
    if spec.PI_gain_rule!="full_H_nominal_current_state":raise ValueError("FULL_H_PI_SPEC_REQUIRED")
    wc=np.array([spec.kp[j]/maps[j].evaluate(0,0,0,spec.PM_temperature_C).differential_H[1,1] for j in range(3)])
    z0=array(spec.operating_state20,(20,));r0=array(spec.operating_iq_reference3,(3,))
    kp=array(spec.kp,(3,));ki=array(spec.ki,(3,))
    if np.any(kp<=0) or np.any(ki<=0):raise ValueError('POSITIVE_PI_GAINS_REQUIRED')
    def full_rhs(z,reference,load):
        voltage=np.zeros((3,2));dz=np.zeros(20)
        for j,m in enumerate(maps):
            theta,w,id_A,iq_A=z[4*j:4*j+4]
            f=m.evaluate(id_A,iq_A,m.pole_pairs*theta,spec.PM_temperature_C,w)
            error=np.array([-id_A,reference[j]-iq_A])
            # Both magnetic speed terms use the frozen nominal field map.
            decoupling=m.pole_pairs*w*(np.array([-f.lambda_dq_Wb[1],f.lambda_dq_Wb[0]])+f.lambda_theta_Wb)
            voltage[j]=(wc[j]*f.differential_H)@error+z[14+2*j:16+2*j]+decoupling
            dz[14+2*j:16+2*j]=ki[j]*error
        if np.max(np.linalg.norm(voltage,axis=1))>=spec.bus_V/math.sqrt(3):
            raise ValueError('NOMINAL_TANGENT_POINT_REQUIRES_UNSATURATED_PI')
        dz[:14]=plant.rhs(z[:14],voltage,load,[spec.PM_temperature_C]*3,
                            Tw=[spec.winding_temperature_C]*3)[0]
        return dz
    load0=float(spec.operating_load_Nm)
    f0=full_rhs(z0,r0,load0)
    eps=np.array([1e-6,1e-5,1e-5,1e-5]*3+[1e-8,1e-5]+[1e-5]*6)
    A=np.empty((20,20));B=np.empty((20,3))
    for j in range(20):
        dz=np.zeros(20);dz[j]=eps[j]
        A[:,j]=(full_rhs(z0+dz,r0,load0)-full_rhs(z0-dz,r0,load0))/(2*eps[j])
    for j in range(3):
        dr=np.zeros(3);dr[j]=1e-5
        B[:,j]=(full_rhs(z0,r0+dr,load0)-full_rhs(z0,r0-dr,load0))/(2e-5)
    E=(full_rhs(z0,r0,load0+1e-3)-full_rhs(z0,r0,load0-1e-3))/(2e-3)
    aug=np.zeros((25,25));aug[:20,:20]=A;aug[:20,20:23]=B;aug[:20,23]=E;aug[:20,24]=f0
    propagators=[expm(aug*t) for t in times]
    Ct=np.zeros((3,20));Cv=np.zeros((3,20))
    for j in range(3):
        Ct[j,4*j]=spec.k[j]/spec.N[j];Ct[j,4*j+1]=spec.c[j]/spec.N[j]
        Ct[j,12]=-spec.k[j];Ct[j,13]=-spec.c[j];Cv[j,4*j+1]=1/spec.N[j]
    cache=dict(schema='B_G4_NOMINAL_FULL20_FULL_H_PI_CACHE_V1',motor_design_id=spec.motor_design_id,
        nominal_model_sha256=nominal_hash,nominal_input=payload,backend_sha256=backend.sha256,
        A20=A.tolist(),B20x3=B.tolist(),E20=E.tolist(),f0_20=f0.tolist(),Ct=Ct.tolist(),Cv=Cv.tolist(),
        Phi=[v[:20,:20].tolist() for v in propagators],
        Gamma_iqref=[v[:20,20:23].tolist() for v in propagators],
        Gamma_load=[v[:20,23].tolist() for v in propagators],
        drift=[v[:20,24].tolist() for v in propagators],
        finite_difference_steps=eps.tolist(),
        prediction_coordinates='deviation from the frozen operating state/input/load plus affine drift',
        scope='LOCAL_NOMINAL_UNSATURATED_TANGENT_CANDIDATE_NOT_FORMAL_G4',
        nominal_field_equations_used=['lambda','Hessian','lambda_theta','Ftheta torque'],
        old_450_model_reused=False,actual_parameters_or_profiles_consumed=False,
        field_extrapolation_permitted=False,formal_G4_cache_accepted=False,G4_pass=False)
    cache['content_sha256']=canonical_hash(cache)
    return cache


def verify_cache_binding(cache,spec,backend):
    data=dict(cache);claimed=data.pop('content_sha256',None)
    if canonical_hash(data)!=claimed:raise ValueError('NOMINAL_CACHE_CONTENT_HASH_MISMATCH')
    if cache['nominal_model_sha256']!=canonical_hash(spec_dict(spec)):
        raise ValueError('NOMINAL_CACHE_MOTOR_BINDING_MISMATCH')
    if cache['backend_sha256']!=backend.sha256:raise ValueError('NOMINAL_CACHE_BACKEND_BINDING_MISMATCH')
    return True


def predict(cache,state20,iq_reference3,estimated_load_Nm):
    spec=cache['nominal_input']
    dz=array(state20,(20,))-array(spec['operating_state20'],(20,))
    dr=array(iq_reference3,(3,))-array(spec['operating_iq_reference3'],(3,))
    dl=float(estimated_load_Nm)-float(spec['operating_load_Nm'])
    result=[]
    for P,B,E,f in zip(cache['Phi'],cache['Gamma_iqref'],cache['Gamma_load'],cache['drift']):
        result.append(np.asarray(spec['operating_state20'])+np.asarray(P)@dz+np.asarray(B)@dr+np.asarray(E)*dl+np.asarray(f))
    states=np.asarray(result);Ct=np.asarray(cache['Ct']);Cv=np.asarray(cache['Cv'])
    return dict(state20=states,branch_torque_Nm=states@Ct.T,branch_velocity_rad_s=states@Cv.T,
                nominal_model_sha256=cache['nominal_model_sha256'],formal_G4_prediction_accepted=False)
