"""Read sealed private exogenous profiles and pair allowed actual uncertainties.

Temperature is an explicitly attached private scenario. Actual magnetic-map
coefficients are preserved; old independent Ld/Lq/psi draws are never applied.
"""
from g4_backend import *
from g4_fourway_driver_v2 import Task,Plant
import hashlib,struct


@dataclasses.dataclass(frozen=True)
class ExogenousProfile:
    metadata: dict
    times: np.ndarray
    reference: np.ndarray
    reference_speed: np.ndarray
    noise: np.ndarray
    load: np.ndarray
    true_capacity: np.ndarray
    received_capacity: np.ndarray
    friction_ratio: np.ndarray
    initial_state: np.ndarray

    def task_at_temperature(self,temperature_C):
        allowed=self.metadata.get('temperature_scenarios_C')
        if allowed is None:allowed=[self.metadata['temperature_C']]
        if float(temperature_C) not in allowed:raise ValueError('UNDECLARED_TASK_TEMPERATURE_SCENARIO')
        n=len(self.times)
        fields=dict(times=self.times,reference=self.reference,reference_speed=self.reference_speed,noise=self.noise,
            load=self.load,true_capacity=self.true_capacity,received_capacity=self.received_capacity,
            temperatures_C=np.full((n,3),temperature_C),initial_state=self.initial_state)
        digest=hashlib.sha256(b''.join(np.asarray(v,dtype='<f8').tobytes(order='C') for v in fields.values())).hexdigest()
        task=Task(self.metadata['case_id']+'_T'+str(temperature_C),**fields,content_sha256=digest);task.validate()
        return task


def load_profile(metadata_path):
    m=read(metadata_path);path=Path(m['path'])
    if sha(path)!=m['sha256']:raise ValueError('PRIVATE_EXOGENOUS_RAW_HASH_MISMATCH')
    with path.open('rb') as f:
        if f.read(8)!=b'G4TASK01':raise ValueError('WRONG_PRIVATE_EXOGENOUS_MAGIC')
        n,no,sub,index,cls=struct.unpack('<5I',f.read(20));dt=struct.unpack('<d',f.read(8))[0]
        if n!=60001 or no!=6000 or n-1!=10*no or dt!=.0001 or not 1<=sub<=16:raise ValueError('PRIVATE_TASK_NUMERICS_MISMATCH')
        if index!=m['index'] or cls!=m['source_class'] or cls!=((index-1)%4+1):raise ValueError('PRIVATE_TASK_CLASS_OR_INDEX_MISMATCH')
        def get(count,shape=None):
            x=np.frombuffer(f.read(count*8),dtype='<f8').copy()
            if len(x)!=count or not np.all(np.isfinite(x)):raise ValueError('TRUNCATED_OR_NONFINITE_PRIVATE_TASK')
            x=x if shape is None else x.reshape(shape,order='F')
            x.setflags(write=False);return x
        initial=get(14);times=get(n);reference=get(n);speed=np.r_[np.repeat(get(no),10),0.]
        noise=get(14*n,(n,14));load=get(n);truecap=get(3*n,(n,3));received=get(3*n,(n,3));friction=get(3*n,(n,3))
        if f.read(1):raise ValueError('PRIVATE_TASK_TRAILING_BYTES')
    if path.stat().st_size!=36+8*(14+26*n+no):raise ValueError('PRIVATE_TASK_BYTE_SIZE_MISMATCH')
    if np.any(truecap<0) or np.any(received<0) or np.any(friction<0):raise ValueError('NEGATIVE_PRIVATE_RESOURCE_OR_FRICTION')
    if m['original_predeclared_heavy']!=(cls==3) or not m['sampled_Ld_Lq_psi_discarded']:
        raise ValueError('PRIVATE_TASK_MEMBERSHIP_OR_MAGNETIC_CONTRACT_MISMATCH')
    return ExogenousProfile(m,times,reference,speed,noise,load,truecap,received,friction,initial)


def realize_actual(nominal_spec,nominal_model_sha256,profile,actual_parameter_contract_sha256):
    """Consumes motor-specific nominal design and one paired ratio realization."""
    ratio=profile.metadata['transferred_ratios'];models=[]
    for j,model in enumerate(nominal_spec.motors):
        data=model_dict(model);data['Rs20_phase_ohm']*=ratio['R20'][j]
        data['metadata']=dict(data['metadata'],actual_R20_ratio=float(ratio['R20'][j]),
                              magnetic_polynomial_coefficients_unchanged=True)
        models.append(model_from_dict(data))
    groups={name:tuple(float(a)*float(b) for a,b in zip(getattr(nominal_spec,name),ratio[key]))
            for name,key in [('rotor_J','rotor_J'),('b','b_initial'),('k','k'),('c','c')]}
    friction=np.asarray(profile.friction_ratio)*np.asarray(nominal_spec.b)[None,:]
    friction_hash=hashlib.sha256(np.asarray(friction,dtype='<f8').tobytes(order='C')).hexdigest()
    realization=dict(motor_design_id=nominal_spec.motor_design_id,nominal_model_sha256=nominal_model_sha256,
        exogenous_raw_sha256=profile.metadata['sha256'],paired_ratios=ratio,geometry_grouped_actual=groups,
        actual_models=[model_dict(m) for m in models],actual_friction_profile_sha256=friction_hash,
        magnetic_map_coefficients_sampled=False,actual_parameter_contract_sha256=actual_parameter_contract_sha256)
    plant=Plant(tuple(models),groups['rotor_J'],groups['b'],nominal_spec.N,groups['k'],groups['c'],
        nominal_spec.Jbeta*ratio['Jbeta'],nominal_spec.bbeta*ratio['bbeta'],nominal_spec.bus_V*ratio['bus'],
        'G4_SHARED_RESOURCE_CONTRACT_FROM_ROOT_PROTOCOL',canonical_hash(realization['actual_models']),
        nominal_spec.motor_design_id,nominal_model_sha256,canonical_hash(realization),actual_parameter_contract_sha256)
    return plant,friction,realization
