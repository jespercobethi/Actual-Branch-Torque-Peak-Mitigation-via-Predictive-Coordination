"""ctypes binding to independent coenergy/RK4 DLL and the frozen v2 ports.

No FEA fit is accepted by this module. Formal release remains a separate gate.
Map JSON is validated in Python then copied into a bounded native C ABI.
"""
from g4_cpp_common import *
import ctypes as ct
import dataclasses
import math
import numpy as np
from g4_coenergy import FieldState
from g4_coenergy_v2 import CoenergyMap
from g4_bridge import public_frame,formal_gate

D=ct.POINTER(ct.c_double)
I=ct.POINTER(ct.c_int32)
OUTER=ct.CFUNCTYPE(ct.c_int,D,D,D,D,ct.c_void_p)
CURRENT=ct.CFUNCTYPE(ct.c_int,D,D,ct.c_double,ct.c_double,D,ct.c_void_p)


class TaskABI(ct.Structure):
    _fields_=[('n',ct.c_int32),('substeps',ct.c_int32),('dt',ct.c_double)]+[
        (key,D) for key in ['reference','speed','noise','load','true_capacity',
                          'received_capacity','Tpm','Twinding','friction','x0']]


class TraceABI(ct.Structure):
    _fields_=[(key,D) for key in ['state','diagnostic','requested','applied','voltage']]+[
        (key,ct.c_int32) for key in ['completed_states','completed_steps','failure_index']]


def array(value,shape=None):
    a=np.array(value,dtype=np.float64,copy=True,order='C')
    if shape is not None and a.shape!=shape:raise ValueError('ARRAY_SHAPE_MISMATCH')
    if not np.all(np.isfinite(a)):raise ValueError('NONFINITE_INPUT_ARRAY')
    return a


def ptr(a):
    return a.ctypes.data_as(D) if a is not None else D()


def model_dict(m):
    return dict(terms=[list(t) for t in m.terms],coefficients=m.coefficients.tolist(),
                temperatures_C=m.temperatures.tolist(),current_center_A=m.center.tolist(),
                current_scale_A=m.scale.tolist(),domain=dict(m.domain),pole_pairs=m.pole_pairs,
                Rs20_phase_ohm=m.Rs20,alpha_R_per_K=m.alpha_R,metadata=dict(m.metadata))


def model_from_dict(data):
    fields=['terms','coefficients','temperatures_C','current_center_A','current_scale_A',
            'domain','pole_pairs','Rs20_phase_ohm','alpha_R_per_K','metadata']
    if data.get('schema') not in (None,'B_G4_SCALAR_COENERGY_MODEL_V2'):
        raise ValueError('UNKNOWN_COENERGY_SCHEMA')
    return CoenergyMap(**{name:data[name] for name in fields})


class Backend:
    def __init__(self,dll):
        self.path=Path(dll).resolve()
        self.sha256=sha(self.path)
        self.lib=ct.CDLL(str(self.path))
        signatures={
          'g4_last_error':([],ct.c_char_p),
          'g4_model_create':([ct.c_int32,ct.c_int32,I,D,D,D],ct.c_void_p),
          'g4_model_destroy':([ct.c_void_p],None),
          'g4_field':([ct.c_void_p,D,D],ct.c_int),
          'g4_electrical':([ct.c_void_p,D,D],ct.c_int),
          'g4_plant_create':([ct.c_void_p,ct.c_void_p,ct.c_void_p,D],ct.c_void_p),
          'g4_plant_destroy':([ct.c_void_p],None),
          'g4_rhs':([ct.c_void_p,D,D,ct.c_double,D,D,D,D,D],ct.c_int),
          'g4_rk4':([ct.c_void_p,D,D,ct.c_double,D,D,D,ct.c_double,ct.c_int32,D],ct.c_int),
          'g4_run':([ct.c_void_p,ct.POINTER(TaskABI),OUTER,CURRENT,ct.c_void_p,ct.POINTER(TraceABI)],ct.c_int)}
        for name,(args,result) in signatures.items():
            f=getattr(self.lib,name);f.argtypes=args;f.restype=result

    def error(self):return self.lib.g4_last_error().decode('utf-8',errors='replace')
    def check(self,result):
        if result:raise ValueError(self.error())


class NativeMap:
    def __init__(self,backend,model):
        self.backend=backend
        self.data=model_dict(model)
        self.content_sha256=canonical_hash(self.data)
        self.python_model=model_from_dict(self.data)
        self.pole_pairs=self.python_model.pole_pairs
        terms=np.array([[a,b,h,int(kind=='sin')] for a,b,h,kind in model.terms],dtype=np.int32,order='C')
        coeff=array(model.coefficients);temperature=array(model.temperatures)
        domain=model.domain
        config=array([*model.center,*model.scale,*domain['id_A'],*domain['iq_A'],
                      *domain['temperature_C'],*domain['omega_rad_s'],domain['dq_norm_max_A'],
                      domain.get('minimum_differential_inductance_H',0),model.pole_pairs,model.Rs20,model.alpha_R])
        self.handle=backend.lib.g4_model_create(len(terms),len(temperature),terms.ctypes.data_as(I),ptr(coeff),ptr(temperature),ptr(config))
        if not self.handle:raise ValueError(backend.error())

    def close(self):
        if getattr(self,'handle',None):self.backend.lib.g4_model_destroy(self.handle);self.handle=None

    def __del__(self):self.close()

    @staticmethod
    def field_result(r):
        return FieldState(float(r[0]),r[1:3].copy(),np.array([[r[3],r[4]],[r[4],r[5]]]),
                          float(r[6]),r[7:9].copy(),float(r[9]),r[10:12].copy())

    def evaluate(self,id_A,iq_A,theta_e,T_C,omega_rad_s=0):
        x=array([id_A,iq_A,theta_e,T_C,omega_rad_s]);out=np.zeros(12)
        self.backend.check(self.backend.lib.g4_field(self.handle,ptr(x),ptr(out)))
        return self.field_result(out)

    def electrical_rhs(self,current_A,voltage_V,theta_e,Tpm_C,omega_rad_s,Tpm_dot_C_s=0,*,Twinding_C=None):
        i=array(current_A,(2,));v=array(voltage_V,(2,))
        Tw=Tpm_C if Twinding_C is None else float(Twinding_C)
        x=array([*i,*v,theta_e,Tpm_C,omega_rad_s,Tpm_dot_C_s,Tw]);out=np.zeros(21)
        self.backend.check(self.backend.lib.g4_electrical(self.handle,ptr(x),ptr(out)))
        values=dict(zip(['torque_Nm','magnetic_energy_J','copper_W','electrical_W','magnetic_denergy_W',
                         'temperature_exchange_W','energy_identity_residual_W'],map(float,out[14:21])))
        return dict(values,dcurrent_A_s=out[12:14].copy(),field=self.field_result(out),
                    winding_temperature_C=Tw,PM_temperature_C=float(Tpm_C),
                    uniform_temperature_assumed=Twinding_C is None,
                    temperature_energy_gauge_identified=False,fully_coupled_electrothermal_validation=False)


class NativePlant:
    def __init__(self,backend,plant):
        self.backend=backend;self.contract=plant
        self.maps=[NativeMap(backend,m) for m in plant.motors]
        if len(self.maps)!=3:raise ValueError('THREE_MOTORS_REQUIRED')
        self.config=array([*plant.rotor_J,*plant.b,*plant.N,*plant.k,*plant.c,plant.Jbeta,plant.bbeta,plant.bus_V])
        self.handle=backend.lib.g4_plant_create(*[m.handle for m in self.maps],ptr(self.config))
        if not self.handle:raise ValueError(backend.error())

    def close(self):
        if getattr(self,'handle',None):self.backend.lib.g4_plant_destroy(self.handle);self.handle=None

    def __del__(self):self.close()

    def rhs(self,x,voltage,load,T,Tw=None,friction=None):
        x=array(x,(14,));u=array(voltage,(3,2));T=array(T,(3,));Tw=T if Tw is None else array(Tw,(3,))
        b=None if friction is None else array(friction,(3,));dx=np.zeros(14);diag=np.zeros(14)
        self.backend.check(self.backend.lib.g4_rhs(self.handle,ptr(x),ptr(u),load,ptr(T),ptr(Tw),ptr(b),ptr(dx),ptr(diag)))
        return dx,dict(actual_branch_torque_Nm=diag[:3].copy(),actual_em_torque_Nm=diag[3:6].copy(),
                       **dict(zip(['energy_J','electrical_W','copper_W','viscous_W','load_power_W',
                                   'temperature_exchange_W','magnetic_denergy_W','energy_identity_residual_W'],map(float,diag[6:]))))

    def step(self,x,voltage,load,T,dt=.0001,substeps=1,*,Tw=None,friction=None):
        x=array(x,(14,));u=array(voltage,(3,2));T=array(T,(3,));Tw=T if Tw is None else array(Tw,(3,))
        b=None if friction is None else array(friction,(3,));out=np.zeros(14)
        self.backend.check(self.backend.lib.g4_rk4(self.handle,ptr(x),ptr(u),load,ptr(T),ptr(Tw),ptr(b),dt,substeps,ptr(out)))
        return out


def run_one(task,plant,controller,*,backend,development_only=False,actual_gate=None,substeps=1):
    n=task.validate()
    if controller.nominal_model_sha256!=plant.nominal_model_sha256:raise ValueError('NOMINAL_MODEL_BINDING_MISMATCH')
    if controller.motor_design_id!=plant.motor_design_id:raise ValueError('DESIGN_BINDING_MISMATCH')
    if not plant.actual_realization_sha256 or not plant.actual_parameter_contract_sha256:
        raise ValueError('FROZEN_ACTUAL_REALIZATION_CONTRACT_REQUIRED')
    if actual_gate is None and not development_only:raise ValueError('Actual physical gates required')
    if not np.all(task.temperatures_C==task.temperatures_C[0,0]):raise ValueError('V2_G4_REQUIRES_FIXED_UNIFORM_TEMPERATURE_PER_TASK')
    frozen={name:array(getattr(task,name)) for name in ['times','reference','reference_speed','noise','load',
              'true_capacity','received_capacity','temperatures_C','initial_state']}
    # Revalidate the copied content; later external mutation cannot alter the run.
    dataclasses.replace(task,**frozen).validate()
    a=frozen
    npplant=NativePlant(backend,plant)
    state=np.zeros((n,14));diagnostic=np.zeros((n-1,14));requested=np.zeros((n-1,3));applied=np.zeros((n-1,3));voltage=np.zeros((n-1,3,2))
    job=TaskABI(n,int(substeps),float(a['times'][1]-a['times'][0]),ptr(a['reference']),ptr(a['reference_speed']),
                ptr(a['noise']),ptr(a['load']),ptr(a['true_capacity']),ptr(a['received_capacity']),
                ptr(a['temperatures_C']),ptr(a['temperatures_C']),D(),ptr(a['initial_state']))
    trace=TraceABI(ptr(state),ptr(diagnostic),ptr(requested),ptr(applied),ptr(voltage),0,0,-1)
    outerstate=None;currentstate=None;callback_error=[]
    @OUTER
    def outer(raw,ref,received,out,context):
        nonlocal outerstate
        try:
            public=public_frame(np.ctypeslib.as_array(raw,(14,)),np.ctypeslib.as_array(ref,(2,)),np.ctypeslib.as_array(received,(3,)))
            result,outerstate=controller.outer(public,outerstate)
            result=array(result,(3,));np.ctypeslib.as_array(out,(3,))[:]=result
            return 0
        except Exception as exc:callback_error.append(str(exc));return 1
    @CURRENT
    def current(raw,request,dt,bus,out,context):
        nonlocal currentstate
        try:
            frame=np.ctypeslib.as_array(raw,(14,)).copy();iq=np.ctypeslib.as_array(request,(3,)).copy()
            result,currentstate=controller.current(frame,iq,currentstate,dt,bus)
            result=array(result,(3,2));np.ctypeslib.as_array(out,(6,))[:]=result.ravel()
            return 0
        except Exception as exc:callback_error.append(str(exc));return 1
    code=backend.lib.g4_run(npplant.handle,ct.byref(job),outer,current,None,ct.byref(trace))
    error=callback_error[-1] if callback_error else backend.error()
    physical=state[:trace.completed_states].copy();steps=int(trace.completed_steps);rows=[]
    for k in range(steps):
        d=diagnostic[k]
        rows.append(dict(actual_branch_torque_Nm=d[:3].tolist(),actual_em_torque_Nm=d[3:6].tolist(),
          **dict(zip(['energy_J','electrical_W','copper_W','viscous_W','load_power_W',
                      'temperature_exchange_W','magnetic_denergy_W','energy_identity_residual_W'],map(float,d[6:]))),
          time_s=float(a['times'][k]),requested_Iq_A=requested[k].tolist(),applied_Iq_A=applied[k].tolist(),
          actual_dq_A=np.hypot(physical[k,[2,6,10]],physical[k,[3,7,11]]).tolist(),voltage_V=voltage[k].tolist(),
          gate_result=actual_gate(physical[k],voltage[k],a['temperatures_C'][k]) if actual_gate else None))
    # Final states enter current and physical-gate metrics as well.
    final_gate=actual_gate(physical[-1],voltage[max(0,steps-1)],a['temperatures_C'][min(len(physical)-1,n-1)]) if actual_gate and len(physical) else None
    failure=None if code==0 else dict(index=int(trace.failure_index),time_s=float(a['times'][max(0,trace.failure_index)]),
                                    reason=error,actual_state=physical[-1].tolist() if len(physical) else None)
    current=np.hypot(physical[:,[2,6,10]],physical[:,[3,7,11]])
    return dict(task_id=task.task_id,task_sha256=task.content_sha256,controller=controller.name,
      motor_model_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,
      actual_realization_sha256=plant.actual_realization_sha256,actual_parameter_contract_sha256=plant.actual_parameter_contract_sha256,
      motor_design_id=plant.motor_design_id,thermal_assumption='Fixed uniform PM and winding temperature per task; not fully coupled electrothermal validation',
      completed=code==0,failure=failure,state=physical,rows=rows,development_only=development_only,
      actual_Id_range_A=[float(physical[:,[2,6,10]].min()),float(physical[:,[2,6,10]].max())],
      actual_Iq_range_A=[float(physical[:,[3,7,11]].min()),float(physical[:,[3,7,11]].max())],
      actual_dq_peak_A=float(current.max()),all_final_states_in_current_metrics=True,final_gate_result=final_gate,
      G4_pass=False,actual_current_clamped=False,native_exit_code=int(code),backend_sha256=backend.sha256,
      completed_steps=steps,compiled_plant_and_RK4=True,outer_execution='CALLER_BOUND_PORT')


def run_four_combinations(task,plants,controllers,protocol,*,backend,development_only=False,actual_gate=None):
    release=formal_gate(protocol)
    if not release['formal_release'] and not development_only:
        raise ValueError('FORMAL_G4_NOT_RELEASED: '+','.join(release['missing_requirements']))
    if set(plants)!={'M_ref','M_new'} or set(controllers)!={'M_ref','M_new'}:raise ValueError('EXACT_TWO_MOTORS_REQUIRED')
    if plants['M_ref'].resource_contract_sha256!=plants['M_new'].resource_contract_sha256:raise ValueError('RESOURCE_CONTRACT_MISMATCH')
    if plants['M_ref'].N!=plants['M_new'].N or plants['M_ref'].bus_V!=plants['M_new'].bus_V:raise ValueError('ACTUAL_RESOURCE_VALUE_MISMATCH')
    budgets={port.tuning_budget_sha256 for ports in controllers.values() for port in ports.values()}
    if len(budgets)!=1:raise ValueError('UNEQUAL_TUNING_BUDGET')
    result={}
    for motor in ('M_ref','M_new'):
        if set(controllers[motor])!={'K_ref','K_new'}:raise ValueError('MISSING_CONTROLLER_COMBINATION')
        for control in ('K_ref','K_new'):
            result[motor+'/'+control]=run_one(task,plants[motor],controllers[motor][control],backend=backend,
                development_only=development_only,actual_gate=actual_gate)
    return dict(results=result,shared_task_sha256=task.content_sha256,release=release,
                formal_statistical_units=0 if development_only else 1,G4_pass=False)
