"""Bounded synthetic software verification; no physical motor/gate inference."""
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,W34,guard,write,event,utc
from g4_coenergy import CoenergyMap,fit_flux_potential
from g4_fourway_driver import Plant,ControllerPort,Task,run_four_combinations


def synthetic(psi=.35):
    return CoenergyMap([(1,0,0,'cos'),(2,0,0,'cos'),(0,2,0,'cos'),(0,4,0,'cos'),
                        (1,1,0,'cos'),(0,0,6,'cos'),(1,0,6,'sin')],
                       [[psi*80,3.2,9.6,-.3,.2,.002,.005],
                        [(psi-.05)*80,3.5,10.,-.3,.2,.002,.005]],
                       [20,120],[0,0],[80,80],
                       dict(id_A=[-5,5],iq_A=[-20,82],temperature_C=[20,120],omega_rad_s=[-60,60],
                            dq_norm_max_A=83,minimum_differential_inductance_H=.0001),
                       3,.033,metadata=dict(evidence='SYNTHETIC_SOFTWARE_TEST_ONLY'))


def main():
    guard();tests=[]
    def check(name,condition,**detail):
        tests.append(dict(name=name,passed=bool(condition),**detail))
        if not condition:raise AssertionError(name)
    m=synthetic();residuals=[]
    for id_A in [-2,0,2]:
        for iq_A in [-20,0,40,80]:
            for theta in [0,.13,.73]:
                for Tdot in [0,.7]:
                    a=m.electrical_rhs([id_A,iq_A],[12,35],theta,60,-20,Tdot)
                    residuals.append(abs(a['energy_identity_residual_W']))
                    check(f'energy_identity_{len(residuals)}',residuals[-1]<1e-9)
    f=m.evaluate(1,60,.13,60,20)
    eps=1e-4
    diff=np.column_stack([(m.evaluate(1+eps,60,.13,60,20).lambda_dq_Wb-m.evaluate(1-eps,60,.13,60,20).lambda_dq_Wb)/(2*eps),
                          (m.evaluate(1,60+eps,.13,60,20).lambda_dq_Wb-m.evaluate(1,60-eps,.13,60,20).lambda_dq_Wb)/(2*eps)])
    check('nonlinear_flux_Hessian_finite_difference',np.max(abs(diff-f.differential_H))<1e-10)
    check('reciprocity_by_single_potential',np.max(abs(f.differential_H-f.differential_H.T))==0)
    check('explicit_rotor_angle_term_nonzero',abs(f.F_theta_AWb)>1e-5)
    samples=[]
    for id_A in [-2,0,2]:
        for iq_A in [-20,0,40,80]:
            for theta in [0,.13,.31,.57,.81]:
                ff=m.evaluate(id_A,iq_A,theta,20)
                e=m.electrical_rhs([id_A,iq_A],[0,0],theta,20,0)
                samples.append(dict(id_A=id_A,iq_A=iq_A,theta_e_rad=theta,
                                    lambda_d_Wb=ff.lambda_dq_Wb[0],lambda_q_Wb=ff.lambda_dq_Wb[1],torque_Nm=e['torque_Nm']))
    fit=fit_flux_potential(m,samples,20,potential_datum=.002)
    check('synthetic_flux_torque_joint_fit',fit['max_weighted_residual']<1e-9,
          max_weighted_residual=fit['max_weighted_residual'],rank=fit['rank'])
    for name,args in [('out_of_current_domain',(6,0,0,20,0)),('out_of_speed_domain',(0,0,0,20,61)),
                      ('out_of_temperature_domain',(0,0,0,121,0))]:
        try:m.evaluate(*args)
        except ValueError:check(name+'_rejected',True)
        else:check(name+'_rejected',False)
    bad=synthetic();bad.coefficients=bad.coefficients.copy();bad.coefficients[:,1]=-3.2
    try:bad.evaluate(0,0,0,20)
    except ValueError:check('nonpositive_energy_Hessian_rejected',True)
    else:check('nonpositive_energy_Hessian_rejected',False)

    n=21;times=np.arange(n)*.0001
    arrays=dict(times=times,reference=np.zeros(n),reference_speed=np.zeros(n),noise=np.zeros((n,14)),
                load=np.zeros(n),true_capacity=np.full((n,3),80.),received_capacity=np.full((n,3),80.),
                temperatures_C=np.full((n,3),20.),initial_state=np.zeros(14))
    digest=hashlib.sha256(b''.join(x.tobytes() for x in arrays.values())).hexdigest()
    task=Task('SYNTHETIC_2MS_NOT_PHYSICAL_VALIDATION',**arrays,content_sha256=digest)
    plants={};controllers={};public_fields=[]
    for name,psi in [('M_ref',.35),('M_new',.36)]:
        mm=synthetic(psi)
        plants[name]=Plant((mm,mm,mm),(.25,)*3,(.002,)*3,(600,)*3,(2e7,)*3,(2e5,)*3,1e5,3000,200,'SYNTHETIC_SHARED_RESOURCE',name)
        controllers[name]={}
        for control,gain in [('K_ref',2.),('K_new',3.)]:
            def outer(public,state):
                public_fields.append(set(public));return np.ones(3)*2,state
            def current(frame,requested,state,dt,bus,gain=gain):
                iq=frame[[3,7,11]];v=np.zeros((3,2));v[:,1]=gain*(requested-iq)
                v*=np.minimum(1.,bus/math.sqrt(3)/np.maximum(np.linalg.norm(v,axis=1),1e-15))[:,None]
                return v,state
            controllers[name][control]=ControllerPort(control,outer,current,'SYNTHETIC_PORT',name,'SAME_ZERO_TUNING')
    result=run_four_combinations(task,plants,controllers,{},development_only=True)
    check('four_combinations_complete',len(result['results'])==4 and all(r['completed'] for r in result['results'].values()))
    check('all_four_share_exact_task_hash',all(r['task_sha256']==digest for r in result['results'].values()))
    check('public_contract_no_private_fields',all(x=={'raw14','reference2','received3'} for x in public_fields))
    check('actual_current_not_clamped',all(r['actual_current_clamped'] is False for r in result['results'].values()))
    check('development_has_zero_formal_units',result['formal_statistical_units']==0)
    try:run_four_combinations(task,plants,controllers,{},development_only=False)
    except ValueError:check('formal_incomplete_models_rejected',True)
    else:check('formal_incomplete_models_rejected',False)
    summary={key:dict(completed=r['completed'],failure=r['failure'],final_state=r['state'][-1].tolist(),
                      observed_dq_peak_A=max(max(q['actual_dq_A']) for q in r['rows'])) for key,r in result['results'].items()}
    report=dict(utc=utc(),status='PASS_ENERGY_CONSISTENT_NONLINEAR_INTERFACE_AND_FOURWAY_SYNTHETIC_DRIVER',
                tests=tests,test_count=len(tests),max_analytic_energy_identity_residual_W=max(residuals),
                synthetic_fit=fit,synthetic_fourway=summary,formal_G4_tasks=0,G4_pass=False,
                evidence_scope='Pure software algebra and2ms synthetic integration. No field-map fit accepted and no new real-motor claim.',
                temperature_gauge_limit='Temperature-dependent additive coenergy datum requires independent definition; flux-only fit cannot identify it.')
    out=R34/'g4_energy_driver_software_tests_v1.json';assert not out.exists();guard();write(out,report)
    event('g4_software','COMPLETE',report=str(out),tests=len(tests),max_energy_residual_W=max(residuals))

if __name__=='__main__':main()
