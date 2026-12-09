"""Separate passive PM/core loss port. Exact ledger, explicit reduction law.

This module does not infer loss curves from thermal envelopes. It requires an
explicit rectilinear source grid and rejects uncovered currents/T/high speed.
The only admitted low-speed continuation is the declared quadratic power law.
"""
from g4_backend import *
import hashlib


@dataclasses.dataclass(frozen=True)
class LossSpec:
    temperatures_C: tuple
    id_A: tuple
    iq_A: tuple
    omega_rad_s: tuple
    values_W: object  # shape nT,nId,nIq,nSpeed,3: PM/stator-core/rotor-core
    source_metadata: dict
    low_speed_law: str='quadratic_power_below_first_positive_speed'
    static_coenergy_excludes_rotating_dissipation: bool=True
    MovingTorque_consumed_by_plant: bool=False
    core_auxiliary_coupled_back_to_field: bool=False
    physical_dynamic_map_accepted: bool=False

    def to_dict(self):
        return dict(schema='B_G4_PASSIVE_NONCOPPER_LOSS_GRID_V1',
            temperatures_C=list(self.temperatures_C),id_A=list(self.id_A),iq_A=list(self.iq_A),
            omega_rad_s=list(self.omega_rad_s),values_W=np.asarray(self.values_W).tolist(),
            source_metadata=self.source_metadata,low_speed_law=self.low_speed_law,
            static_coenergy_excludes_rotating_dissipation=self.static_coenergy_excludes_rotating_dissipation,
            MovingTorque_consumed_by_plant=self.MovingTorque_consumed_by_plant,
            core_auxiliary_coupled_back_to_field=self.core_auxiliary_coupled_back_to_field,
            physical_dynamic_map_accepted=self.physical_dynamic_map_accepted)


class LossBackend(Backend):
    def __init__(self,dll):
        super().__init__(dll)
        signatures={
          'g4_loss_create':([I,D,D],ct.c_void_p),
          'g4_loss_destroy':([ct.c_void_p],None),
          'g4_loss_evaluate':([ct.c_void_p,D,D],ct.c_int),
          'g4_loss_plant_create':([ct.c_void_p]*4,ct.c_void_p),
          'g4_loss_plant_destroy':([ct.c_void_p],None),
          'g4_loss_rhs':([ct.c_void_p,D,D,ct.c_double,D,D,D,D,D],ct.c_int),
          'g4_loss_rk4':([ct.c_void_p,D,D,ct.c_double,D,D,D,ct.c_double,ct.c_int32,D],ct.c_int),
          'g4_loss_run':([ct.c_void_p,ct.POINTER(TaskABI),OUTER,CURRENT,ct.c_void_p,ct.POINTER(TraceABI)],ct.c_int)}
        for name,(args,result) in signatures.items():
            f=getattr(self.lib,name);f.argtypes=args;f.restype=result


class NativeLoss:
    def __init__(self,backend,spec):
        if spec.low_speed_law!='quadratic_power_below_first_positive_speed':raise ValueError('UNFROZEN_LOW_SPEED_LAW')
        if not spec.static_coenergy_excludes_rotating_dissipation or spec.MovingTorque_consumed_by_plant:
            raise ValueError('ROTATING_LOSS_DOUBLE_COUNTING_OR_SOURCE_CONFLICT')
        self.backend=backend;self.spec=spec;self.content_sha256=canonical_hash(spec.to_dict())
        axes=[array(v) for v in [spec.temperatures_C,spec.id_A,spec.iq_A,spec.omega_rad_s]]
        dims=np.array([len(a) for a in axes],dtype=np.int32);values=array(spec.values_W,tuple(dims)+(3,))
        ax=np.concatenate(axes)
        self.handle=backend.lib.g4_loss_create(dims.ctypes.data_as(I),ptr(ax),ptr(values))
        if not self.handle:raise ValueError(backend.error())

    def close(self):
        if getattr(self,'handle',None):self.backend.lib.g4_loss_destroy(self.handle);self.handle=None

    def __del__(self):self.close()

    def evaluate(self,T,id_A,iq_A,omega_rad_s):
        x=array([T,id_A,iq_A,omega_rad_s]);out=np.zeros(4)
        self.backend.check(self.backend.lib.g4_loss_evaluate(self.handle,ptr(x),ptr(out)))
        return dict(PM_eddy_W=float(out[0]),stator_core_aux_W=float(out[1]),rotor_core_aux_W=float(out[2]),
                    passive_drag_torque_Nm=float(out[3]),total_noncopper_W=float(sum(out[:3])),
                    mechanical_dissipation_W=float(out[3]*omega_rad_s),
                    low_speed_conditional_law_used=abs(omega_rad_s)<self.spec.omega_rad_s[0],
                    physical_dynamic_map_accepted=self.spec.physical_dynamic_map_accepted)


def ledger(d):
    result=dict(actual_branch_torque_Nm=d[:3].tolist(),actual_em_torque_Nm=d[3:6].tolist(),
        **dict(zip(['energy_J','electrical_W','copper_W','viscous_W','load_power_W',
                    'temperature_exchange_W','magnetic_denergy_W','energy_identity_residual_W'],map(float,d[6:14]))),
        PM_eddy_W=d[14:17].tolist(),stator_core_aux_W=d[17:20].tolist(),rotor_core_aux_W=d[20:23].tolist(),
        passive_noncopper_drag_Nm=d[23:26].tolist(),total_noncopper_W=float(d[26]),
        mechanical_viscous_and_branch_damping_counted_once=True,
        static_coenergy_torque_before_passive_drag=True)
    return result


class NativeDissipativePlant:
    def __init__(self,backend,plant,losses):
        if len(losses)!=3:raise ValueError('THREE_EXPLICIT_LOSS_SPECS_REQUIRED')
        self.backend=backend;self.base=NativePlant(backend,plant);self.contract=plant
        self.losses=[NativeLoss(backend,l) for l in losses]
        self.handle=backend.lib.g4_loss_plant_create(self.base.handle,*[l.handle for l in self.losses])
        if not self.handle:raise ValueError(backend.error())

    def close(self):
        if getattr(self,'handle',None):self.backend.lib.g4_loss_plant_destroy(self.handle);self.handle=None

    def __del__(self):self.close()

    def rhs(self,x,voltage,load,T,*,Tw=None,friction=None):
        x=array(x,(14,));u=array(voltage,(3,2));T=array(T,(3,));Tw=T if Tw is None else array(Tw,(3,))
        b=None if friction is None else array(friction,(3,));dx=np.zeros(14);diag=np.zeros(27)
        self.backend.check(self.backend.lib.g4_loss_rhs(self.handle,ptr(x),ptr(u),load,ptr(T),ptr(Tw),ptr(b),ptr(dx),ptr(diag)))
        return dx,ledger(diag)

    def step(self,x,voltage,load,T,dt=.0001,substeps=1,*,Tw=None,friction=None):
        x=array(x,(14,));u=array(voltage,(3,2));T=array(T,(3,));Tw=T if Tw is None else array(Tw,(3,))
        b=None if friction is None else array(friction,(3,));out=np.zeros(14)
        self.backend.check(self.backend.lib.g4_loss_rk4(self.handle,ptr(x),ptr(u),load,ptr(T),ptr(Tw),ptr(b),dt,substeps,ptr(out)))
        return out


def run_one_with_loss(task,plant,controller,losses,*,backend,development_only=False,actual_gate=None,substeps=1,friction_profile=None):
    n=task.validate()
    if controller.nominal_model_sha256!=plant.nominal_model_sha256:raise ValueError('NOMINAL_MODEL_BINDING_MISMATCH')
    if controller.motor_design_id!=plant.motor_design_id:raise ValueError('DESIGN_BINDING_MISMATCH')
    if not plant.actual_realization_sha256 or not plant.actual_parameter_contract_sha256:raise ValueError('FROZEN_ACTUAL_REALIZATION_CONTRACT_REQUIRED')
    if actual_gate is None and not development_only:raise ValueError('Actual physical gates required')
    if not development_only and not all(l.physical_dynamic_map_accepted for l in losses):raise ValueError('NONCOPPER_LOSS_MAP_ACCEPTANCE_REQUIRED')
    frozen={name:array(getattr(task,name)) for name in ['times','reference','reference_speed','noise','load',
             'true_capacity','received_capacity','temperatures_C','initial_state']}
    dataclasses.replace(task,**frozen).validate();a=frozen
    friction=None if friction_profile is None else array(friction_profile,(n,3))
    friction_hash=None if friction is None else hashlib.sha256(friction.astype('<f8').tobytes(order='C')).hexdigest()
    native=NativeDissipativePlant(backend,plant,losses)
    state=np.zeros((n,14));diagnostic=np.zeros((n-1,27));requested=np.zeros((n-1,3));applied=np.zeros((n-1,3));voltage=np.zeros((n-1,3,2))
    job=TaskABI(n,int(substeps),float(a['times'][1]-a['times'][0]),ptr(a['reference']),ptr(a['reference_speed']),
        ptr(a['noise']),ptr(a['load']),ptr(a['true_capacity']),ptr(a['received_capacity']),ptr(a['temperatures_C']),
        ptr(a['temperatures_C']),ptr(friction),ptr(a['initial_state']))
    trace=TraceABI(ptr(state),ptr(diagnostic),ptr(requested),ptr(applied),ptr(voltage),0,0,-1)
    outerstate=None;currentstate=None;errors=[]
    @OUTER
    def outer(raw,ref,received,out,context):
        nonlocal outerstate
        try:
            public=public_frame(np.ctypeslib.as_array(raw,(14,)),np.ctypeslib.as_array(ref,(2,)),np.ctypeslib.as_array(received,(3,)))
            value,outerstate=controller.outer(public,outerstate)
            np.ctypeslib.as_array(out,(3,))[:]=array(value,(3,));return 0
        except Exception as exc:errors.append(str(exc));return 1
    @CURRENT
    def current(raw,reference,dt,bus,out,context):
        nonlocal currentstate
        try:
            value,currentstate=controller.current(np.ctypeslib.as_array(raw,(14,)).copy(),
                np.ctypeslib.as_array(reference,(3,)).copy(),currentstate,dt,bus)
            np.ctypeslib.as_array(out,(6,))[:]=array(value,(3,2)).ravel();return 0
        except Exception as exc:errors.append(str(exc));return 1
    code=backend.lib.g4_loss_run(native.handle,ct.byref(job),outer,current,None,ct.byref(trace))
    reason=errors[-1] if errors else backend.error();physical=state[:trace.completed_states].copy();rows=[]
    for k in range(trace.completed_steps):
        row=ledger(diagnostic[k]);row.update(time_s=float(a['times'][k]),requested_Iq_A=requested[k].tolist(),
            applied_Iq_A=applied[k].tolist(),voltage_V=voltage[k].tolist(),
            actual_dq_A=np.hypot(physical[k,[2,6,10]],physical[k,[3,7,11]]).tolist(),
            gate_result=actual_gate(physical[k],voltage[k],a['temperatures_C'][k]) if actual_gate else None)
        rows.append(row)
    failure=None if code==0 else dict(index=int(trace.failure_index),time_s=float(a['times'][max(0,trace.failure_index)]),
        reason=reason,actual_state=physical[-1].tolist() if len(physical) else None)
    currents=np.hypot(physical[:,[2,6,10]],physical[:,[3,7,11]])
    return dict(task_id=task.task_id,task_sha256=task.content_sha256,controller=controller.name,
        motor_model_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,
        actual_realization_sha256=plant.actual_realization_sha256,actual_parameter_contract_sha256=plant.actual_parameter_contract_sha256,
        motor_design_id=plant.motor_design_id,completed=code==0,failure=failure,state=physical,rows=rows,
        requested=requested[:trace.completed_steps].copy(),applied=applied[:trace.completed_steps].copy(),voltage=voltage[:trace.completed_steps].copy(),
        native_ledger=diagnostic[:trace.completed_steps].copy(),
        actual_Id_range_A=[float(physical[:,[2,6,10]].min()),float(physical[:,[2,6,10]].max())],
        actual_Iq_range_A=[float(physical[:,[3,7,11]].min()),float(physical[:,[3,7,11]].max())],
        actual_dq_peak_A=float(currents.max()),actual_current_clamped=False,all_final_states_in_current_metrics=True,
        final_gate_result=actual_gate(physical[-1],voltage[max(0,trace.completed_steps-1)],a['temperatures_C'][len(physical)-1]) if actual_gate and len(physical) else None,
        native_exit_code=int(code),compiled_plant_and_RK4=True,development_only=development_only,
        passive_loss_models_sha256=[l.content_sha256 for l in native.losses],
        loss_low_speed_assumption=losses[0].low_speed_law,MovingTorque_used_by_plant=False,
        friction_profile_sha256=friction_hash,
        physical_task_sha256=canonical_hash(dict(base_task=task.content_sha256,friction_profile=friction_hash)),
        additional_10W_mechanical_torque_added=False,backend_sha256=backend.sha256,formal_G4_tasks=0,G4_pass=False)
