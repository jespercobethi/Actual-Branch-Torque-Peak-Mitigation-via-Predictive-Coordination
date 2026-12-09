"""Verify separate nominal/actual provenance and winding/PM temperatures."""
import hashlib
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,read,write,sha,guard,event,utc
from g4_coenergy_v2 import CoenergyMap,fit_flux_potential
from g4_fourway_driver_v2 import Plant,ControllerPort,Task,run_four_combinations


def model(psi,realized_R):
    return CoenergyMap([(1,0,0,'cos'),(2,0,0,'cos'),(0,2,0,'cos'),(0,4,0,'cos'),(1,1,0,'cos')],
        [[psi*80,3.2,9.6,-.3,.2],[(psi-.05)*80,3.5,10.,-.3,.2]],[20,120],[0,0],[80,80],
        dict(id_A=[-5,5],iq_A=[-20,82],temperature_C=[20,120],omega_rad_s=[-60,60],dq_norm_max_A=83,
             minimum_differential_inductance_H=.0001),3,realized_R,metadata=dict(evidence='SYNTHETIC_ONLY'))


def main():
    guard();tests=[]
    def check(name,passed,**kw):
        tests.append(dict(name=name,passed=bool(passed),**kw));assert passed,name
    m=model(.35,.033*1.1)
    a=m.electrical_rhs([1,60],[12,35],.13,20,20,Twinding_C=100)
    b=m.electrical_rhs([1,60],[12,35],.13,20,20,Twinding_C=20)
    check('winding_and_PM_temperature_separate',a['copper_W']>b['copper_W'] and a['torque_Nm']==b['torque_Nm'])
    check('split_temperature_constant_PM_energy',abs(a['energy_identity_residual_W'])<1e-9)
    try:m.electrical_rhs([1,60],[12,35],.13,20,20,.1)
    except ValueError:check('unidentified_PM_temperature_exchange_rejected',True)
    else:check('unidentified_PM_temperature_exchange_rejected',False)
    ff=m.evaluate(0,60,0,20)
    samples=[dict(id_A=0,iq_A=60,theta_e_rad=0,lambda_d_Wb=ff.lambda_dq_Wb[0],lambda_q_Wb=ff.lambda_dq_Wb[1])]
    fitted=fit_flux_potential(m,samples,20,potential_datum=0)
    check('arbitrary_zero_datum_not_physical_identification',fitted['potential_gauge_fixed'] and not fitted['temperature_energy_gauge_identified'])
    n=21;arrays=dict(times=np.arange(n)*.0001,reference=np.zeros(n),reference_speed=np.zeros(n),noise=np.zeros((n,14)),
        load=np.zeros(n),true_capacity=np.ones((n,3))*80,received_capacity=np.ones((n,3))*80,
        temperatures_C=np.ones((n,3))*20,initial_state=np.zeros(14))
    digest=hashlib.sha256(b''.join(v.tobytes() for v in arrays.values())).hexdigest()
    task=Task('SYNTHETIC_REALIZATION_TEST_ONLY',**arrays,content_sha256=digest)
    plants={};controllers={};public_fields=[]
    for name,psi in [('M_ref',.35),('M_new',.36)]:
        mm=model(psi,.033*1.1)
        plants[name]=Plant(motors=(mm,)*3,rotor_J=(.25*.8,)*3,b=(.002,)*3,N=(600,)*3,k=(2e7,)*3,c=(2e5,)*3,
                          Jbeta=1e5,bbeta=3000,bus_V=200,resource_contract_sha256='SAME_SYNTHETIC_RESOURCE',
                          field_model_sha256=name+'_actual_field',motor_design_id=name,
                          nominal_model_sha256=name+'_nominal',actual_realization_sha256=name+'_realization_Rp10_Jm20',
                          actual_parameter_contract_sha256='SYNTHETIC_FROZEN_Rp10_Jm20')
        controllers[name]={}
        for k in ['K_ref','K_new']:
            def outer(frame,state):
                public_fields.append(set(frame));return np.ones(3)*2,state
            def current(frame,requested,state,dt,bus):
                v=np.zeros((3,2));v[:,1]=2*(requested-frame[[3,7,11]]);return v,state
            controllers[name][k]=ControllerPort(k,outer,current,'SYNTHETIC_SOURCE',name+'_nominal','SAME_SYNTHETIC_TUNING',name)
    result=run_four_combinations(task,plants,controllers,{},development_only=True)
    check('actual_Rs_J_perturbation_allowed_with_nominal_controller',all(p['completed'] for p in result['results'].values()))
    check('nominal_and_actual_hashes_stay_distinct',all(r['nominal_model_sha256']!=r['motor_model_sha256'] for r in result['results'].values()))
    check('actual_model_not_in_public_controller_frame',all(f=={'raw14','reference2','received3'} for f in public_fields))
    check('final_states_count_in_actual_current_metrics',all(r['all_final_states_in_current_metrics'] for r in result['results'].values()))
    here=Path(__file__).resolve().parent
    report=dict(utc=utc(),status='PASS_V2_NOMINAL_ACTUAL_AND_TEMPERATURE_CONTRACT',tests=tests,test_count=len(tests),
                test_actual_Rs_factor=1.1,test_actual_J_factor=.8,
                sources=[dict(path=str(here/name),sha256=sha(here/name)) for name in
                         ['g4_coenergy_v2.py','g4_fourway_driver_v2.py','g4_test_nominal_realization_v2.py']],
                evidence_scope='Pure synthetic interface test only; no actual field-model perturbation validity established',
                formal_G4_tasks=0,G4_pass=False,fully_coupled_electrothermal_validation=False)
    out=R34/'g4_nominal_realization_v2_tests.json';assert not out.exists();write(out,report);guard()
    event('g4_software','V2_CONTRACT_VERIFIED',report=str(out),tests=len(tests))

if __name__=='__main__':main()
