"""V2: nominal design and actual frozen realization are distinct; fixed uniform T scenarios."""
"""Independent four-combination driver skeleton with private plant exogenous data.

No default tasks/seeds, no default accepted motor, no silent field extrapolation.
ControllerPort must bind frozen motor-specific nominal cache/tuning provenance.
"""
from dataclasses import dataclass
import hashlib
import math
from typing import Callable
import numpy as np
from g4_bridge import public_frame, formal_gate


@dataclass(frozen=True)
class Plant:
    motors: tuple
    rotor_J: tuple
    b: tuple
    N: tuple
    k: tuple
    c: tuple
    Jbeta: float
    bbeta: float
    bus_V: float
    resource_contract_sha256: str
    field_model_sha256: str
    motor_design_id: str
    nominal_model_sha256: str
    actual_realization_sha256: str
    actual_parameter_contract_sha256: str


@dataclass(frozen=True)
class ControllerPort:
    name: str
    outer: Callable
    current: Callable
    source_sha256: str
    nominal_model_sha256: str
    tuning_budget_sha256: str
    motor_design_id: str


@dataclass(frozen=True)
class Task:
    task_id: str
    times: np.ndarray
    reference: np.ndarray
    reference_speed: np.ndarray
    noise: np.ndarray
    load: np.ndarray
    true_capacity: np.ndarray
    received_capacity: np.ndarray
    temperatures_C: np.ndarray
    initial_state: np.ndarray
    content_sha256: str

    def validate(self):
        n=len(self.times)
        for name,shape in [('reference',(n,)),('reference_speed',(n,)),('noise',(n,14)),
                           ('load',(n,)),('true_capacity',(n,3)),('received_capacity',(n,3)),
                           ('temperatures_C',(n,3)),('initial_state',(14,))]:
            x=np.asarray(getattr(self,name))
            if x.shape!=shape or not np.all(np.isfinite(x)):raise ValueError('Task shape/finite '+name)
        if n<2 or self.times[0]!=0 or not np.allclose(np.diff(self.times),.0001,rtol=0,atol=1e-12):
            raise ValueError('Driver requires the frozen 0.1ms physical period')
        if np.any(self.true_capacity<0) or np.any(self.received_capacity<0):raise ValueError('Negative capacity')
        if not self.content_sha256:raise ValueError('Task content hash required')
        data=[self.times,self.reference,self.reference_speed,self.noise,self.load,self.true_capacity,
              self.received_capacity,self.temperatures_C,self.initial_state]
        digest=hashlib.sha256(b''.join(np.asarray(v,dtype='<f8').tobytes(order='C') for v in data)).hexdigest()
        if digest!=self.content_sha256:raise ValueError('TASK_CONTENT_HASH_MISMATCH')
        return n


def rhs(x,voltage,plant,load,T,Tdot):
    dx=np.zeros(14);torque=[];em=[];pe=cu=wm=exchange=0.
    for j,motor in enumerate(plant.motors):
        th,w,id_A,iq_A=x[4*j:4*j+4]
        rel=th/plant.N[j]-x[12];dv=w/plant.N[j]-x[13]
        tau=plant.k[j]*rel+plant.c[j]*dv
        e=motor.electrical_rhs((id_A,iq_A),voltage[j],motor.pole_pairs*th,T[j],w,Tdot[j])
        dx[4*j]=w
        dx[4*j+1]=(e['torque_Nm']-tau/plant.N[j]-plant.b[j]*w)/plant.rotor_J[j]
        dx[4*j+2:4*j+4]=e['dcurrent_A_s']
        torque.append(tau);em.append(e['torque_Nm']);pe+=e['electrical_W'];cu+=e['copper_W']
        wm+=e['magnetic_energy_J'];exchange+=e['temperature_exchange_W']
    dx[12]=x[13];dx[13]=(sum(torque)-load-plant.bbeta*x[13])/plant.Jbeta
    energy=wm+.5*plant.Jbeta*x[13]**2
    viscous=plant.bbeta*x[13]**2
    for j in range(3):
        rel=x[4*j]/plant.N[j]-x[12];dv=x[4*j+1]/plant.N[j]-x[13]
        energy+=.5*plant.rotor_J[j]*x[4*j+1]**2+.5*plant.k[j]*rel**2
        viscous+=plant.b[j]*x[4*j+1]**2+plant.c[j]*dv**2
    return dx,dict(actual_branch_torque_Nm=torque,actual_em_torque_Nm=em,
                   energy_J=energy,electrical_W=pe,copper_W=cu,viscous_W=viscous,
                   load_power_W=load*x[13],temperature_exchange_W=exchange)


def run_one(task,plant,controller,*,development_only=False,actual_gate=None):
    """Controller sees current measured state/reference/received capacity only.

    actual_gate is an explicit frozen reporting function; this driver never
    clips actual states. A hard protection action must be separately frozen.
    """
    n=task.validate();dt=float(task.times[1]-task.times[0])
    if len(plant.motors)!=3:raise ValueError('Three motor models required')
    if controller.nominal_model_sha256!=plant.nominal_model_sha256:raise ValueError('NOMINAL_MODEL_BINDING_MISMATCH')
    if controller.motor_design_id!=plant.motor_design_id:raise ValueError('DESIGN_BINDING_MISMATCH')
    if not plant.actual_realization_sha256 or not plant.actual_parameter_contract_sha256:raise ValueError('FROZEN_ACTUAL_REALIZATION_CONTRACT_REQUIRED')
    if not np.all(task.temperatures_C==task.temperatures_C[0,0]):raise ValueError('V2_G4_REQUIRES_FIXED_UNIFORM_TEMPERATURE_PER_TASK')
    if actual_gate is None and not development_only:raise ValueError('Actual physical gates required')
    x=np.array(task.initial_state,dtype=float,copy=True);ostate=None;cstate=None
    states=[];rows=[];requested=np.zeros(3);failure=None
    for index,time in enumerate(task.times):
        states.append(x.copy())
        if index==n-1:break
        frame=x+task.noise[index]
        try:
            if index%10==0:
                public=public_frame(frame,(task.reference[index],task.reference_speed[index]),task.received_capacity[index])
                requested,ostate=controller.outer(public,ostate)
                requested=np.asarray(requested,dtype=float)
                if requested.shape!=(3,) or not np.all(np.isfinite(requested)):raise ValueError('Invalid outer request')
            applied=np.clip(requested,-task.true_capacity[index],task.true_capacity[index])
            # The actuator-side bus saturation/AW stays inside the current port,
            # as in the frozen physical runner. It never reaches outer().
            voltage,cstate=controller.current(frame,applied,cstate,dt,plant.bus_V)
            voltage=np.asarray(voltage,dtype=float)
            if voltage.shape!=(3,2) or not np.all(np.isfinite(voltage)):raise ValueError('Invalid PI voltage')
            if np.max(np.linalg.norm(voltage,axis=1))>plant.bus_V/math.sqrt(3)+1e-10:
                raise ValueError('CURRENT_PORT_PHYSICAL_BUS_LIMIT_FAILURE')
            T=task.temperatures_C[index]
            Tdot=(task.temperatures_C[index+1]-T)/dt
            k1,diag=rhs(x,voltage,plant,task.load[index],T,Tdot)
            k2,_=rhs(x+dt*k1/2,voltage,plant,task.load[index],T+dt*Tdot/2,Tdot)
            k3,_=rhs(x+dt*k2/2,voltage,plant,task.load[index],T+dt*Tdot/2,Tdot)
            k4,_=rhs(x+dt*k3,voltage,plant,task.load[index],T+dt*Tdot,Tdot)
            nextx=x+dt*(k1+2*k2+2*k3+k4)/6
            if not np.all(np.isfinite(nextx)):raise ValueError('Nonfinite RK4 state')
            actualdq=np.hypot(x[[2,6,10]],x[[3,7,11]])
            diag.update(time_s=float(time),requested_Iq_A=requested.tolist(),applied_Iq_A=applied.tolist(),
                        actual_dq_A=actualdq.tolist(),voltage_V=voltage.tolist(),
                        gate_result=actual_gate(x,voltage,T) if actual_gate else None)
            rows.append(diag);x=nextx
        except (ValueError,ArithmeticError,np.linalg.LinAlgError) as exc:
            failure=dict(index=index,time_s=float(time),reason=str(exc),actual_state=x.tolist())
            break
    physical=np.asarray(states)
    current=np.hypot(physical[:,[2,6,10]],physical[:,[3,7,11]])
    return dict(task_id=task.task_id,task_sha256=task.content_sha256,controller=controller.name,
                motor_model_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,actual_realization_sha256=plant.actual_realization_sha256,actual_parameter_contract_sha256=plant.actual_parameter_contract_sha256,motor_design_id=plant.motor_design_id,thermal_assumption='Fixed uniform PM and winding temperature per task; not fully coupled electrothermal validation',completed=failure is None,failure=failure,
                state=physical,rows=rows,development_only=development_only,
                actual_Id_range_A=[float(physical[:,[2,6,10]].min()),float(physical[:,[2,6,10]].max())],
                actual_Iq_range_A=[float(physical[:,[3,7,11]].min()),float(physical[:,[3,7,11]].max())],
                actual_dq_peak_A=float(current.max()),all_final_states_in_current_metrics=True,
                G4_pass=False,actual_current_clamped=False)


def run_four_combinations(task,plants,controllers,protocol,*,development_only=False,actual_gate=None):
    release=formal_gate(protocol)
    if not release['formal_release'] and not development_only:
        raise ValueError('FORMAL_G4_NOT_RELEASED: '+','.join(release['missing_requirements']))
    if set(plants)!={'M_ref','M_new'} or set(controllers)!={'M_ref','M_new'}:
        raise ValueError('Exactly two motor models with two motor-specific controller ports required')
    if plants['M_ref'].resource_contract_sha256!=plants['M_new'].resource_contract_sha256:
        raise ValueError('RESOURCE_CONTRACT_MISMATCH')
    if plants['M_ref'].N!=plants['M_new'].N or plants['M_ref'].bus_V!=plants['M_new'].bus_V:
        raise ValueError('ACTUAL_RESOURCE_VALUE_MISMATCH')
    budgets={port.tuning_budget_sha256 for ports in controllers.values() for port in ports.values()}
    if len(budgets)!=1:raise ValueError('UNEQUAL_TUNING_BUDGET')
    results={}
    for m in ('M_ref','M_new'):
        if set(controllers[m])!={'K_ref','K_new'}:raise ValueError('Missing controller combination')
        for k in ('K_ref','K_new'):
            results[m+'/'+k]=run_one(task,plants[m],controllers[m][k],development_only=development_only,actual_gate=actual_gate)
    return dict(results=results,shared_task_sha256=task.content_sha256,
                release=release,formal_statistical_units=0 if development_only else 1,G4_pass=False)
