"""Bounded independent compiled/Python comparison. Zero formal G4 trajectories."""
from g4_cpp_common import *
from g4_backend import *
from g4_nominal_cache import NominalSpec,build_nominal_cache,verify_cache_binding,predict
from g4_fourway_driver_v2 import Plant,ControllerPort,Task,rhs as python_rhs,run_one as python_run
import hashlib
import argparse


def synthetic(psi=.35,linear=False):
    terms=[(1,0,0,'cos'),(2,0,0,'cos'),(0,2,0,'cos')]
    coefficients=[[psi*80,3.2,9.6],[(psi-.02)*80,3.3,9.8],[(psi-.05)*80,3.5,10.]]
    if not linear:
        terms.extend([(0,4,0,'cos'),(1,1,0,'cos'),(0,0,6,'cos'),(1,0,6,'sin')])
        coefficients=[c+[-.3,.2,.002,.005] for c in coefficients]
    return CoenergyMap(terms,coefficients,[20,80,120],[0,0],[80,80],
        dict(id_A=[-5,5],iq_A=[-20,82],temperature_C=[20,120],omega_rad_s=[-60,60],
             dq_norm_max_A=83,minimum_differential_inductance_H=.0001),3,.033,
        metadata=dict(evidence='SYNTHETIC_SOFTWARE_TEST_ONLY'))


def plant(motor,name='M_ref',actual='SYNTHETIC_ACTUAL'):
    return Plant((motor,)*3,(.25,)*3,(.002,)*3,(600,)*3,(2e7,)*3,(2e5,)*3,
                 1e5,3000,200,'SHARED_SYNTHETIC_RESOURCE',canonical_hash(model_dict(motor)),name,
                 canonical_hash(dict(design=name,map=model_dict(motor))),actual,'SYNTHETIC_UNCERTAINTY_CONTRACT')


def field_array(f):
    return np.r_[f.F_AWb,f.lambda_dq_Wb,f.differential_H[0,0],f.differential_H[0,1],f.differential_H[1,1],
                 f.F_theta_AWb,f.lambda_theta_Wb,f.F_temperature_AWb_K,f.lambda_temperature_Wb_K]


def electric_array(e):
    return np.r_[field_array(e['field']),e['dcurrent_A_s'],*[e[k] for k in
        ['torque_Nm','magnetic_energy_J','copper_W','electrical_W','magnetic_denergy_W',
         'temperature_exchange_W','energy_identity_residual_W']]]


def task(n=201,initial=None,**changes):
    arrays=dict(times=np.arange(n)*.0001,reference=np.zeros(n),reference_speed=np.zeros(n),
                noise=np.zeros((n,14)),load=np.zeros(n),true_capacity=np.full((n,3),80.),
                received_capacity=np.full((n,3),80.),temperatures_C=np.full((n,3),20.),
                initial_state=np.zeros(14) if initial is None else initial)
    arrays.update(changes)
    digest=hashlib.sha256(b''.join(np.asarray(x,dtype='<f8').tobytes(order='C') for x in arrays.values())).hexdigest()
    return Task('SYNTHETIC_COMPILED_COMPARISON',**arrays,content_sha256=digest)


def port(p,name='K_ref',gain=2,seen=None):
    def outer(public,state):
        if seen is not None:seen.append(public)
        return np.full(3,2.),state
    def current(frame,reference,state,dt,bus):
        voltage=np.zeros((3,2));voltage[:,1]=gain*(reference-frame[[3,7,11]])
        voltage*=np.minimum(1,bus/math.sqrt(3)/np.maximum(np.linalg.norm(voltage,axis=1),1e-15))[:,None]
        return voltage,state
    return ControllerPort(name,outer,current,'SYNTHETIC_PORT_ONLY',p.nominal_model_sha256,'SAME_ZERO_TUNING',p.motor_design_id)


def main(args):
    guard();backend=Backend(args.dll);checks=[]
    def check(name,passed,**detail):
        checks.append(dict(name=name,passed=bool(passed),**detail))
        if not passed:raise AssertionError(name)
    print('START_CPP_PYTHON_VALIDATION',backend.path,flush=True)
    motor=synthetic();native=NativeMap(backend,motor)
    differences=[];residuals=[]
    for id_A in [-2,0,2]:
      for iq_A in [-20,0,40,80]:
       for theta in [0,.13,.73]:
        for T in [20,60,80,120]:
         for Tw in [T,100.]:
            a=motor.electrical_rhs([id_A,iq_A],[12,35],theta,T,-20,Twinding_C=Tw)
            b=native.electrical_rhs([id_A,iq_A],[12,35],theta,T,-20,Twinding_C=Tw)
            differences.append(float(np.max(abs(electric_array(a)-electric_array(b)))))
            residuals.append(abs(b['energy_identity_residual_W']))
    check('compiled_python_field_electrical_288_inputs',max(differences)<1e-8,
          maximum_absolute_difference=max(differences),input_count=len(differences))
    check('analytic_energy_identity_fixed_Tpm_and_separate_Tw',max(residuals)<1e-9,maximum_residual_W=max(residuals))
    f=native.evaluate(1,60,.13,80,20)
    eps=1e-4
    H=np.column_stack([(native.evaluate(1+eps,60,.13,80,20).lambda_dq_Wb-native.evaluate(1-eps,60,.13,80,20).lambda_dq_Wb)/(2*eps),
                       (native.evaluate(1,60+eps,.13,80,20).lambda_dq_Wb-native.evaluate(1,60-eps,.13,80,20).lambda_dq_Wb)/(2*eps)])
    check('compiled_Hessian_finite_difference',np.max(abs(H-f.differential_H))<1e-10,maximum_H_difference=float(np.max(abs(H-f.differential_H))))
    check('compiled_Hessian_reciprocity',np.array_equal(f.differential_H,f.differential_H.T))
    check('compiled_explicit_angle_term_nonzero',abs(f.F_theta_AWb)>1e-5)
    for name,operation in [('Id_outside',lambda:native.evaluate(6,0,0,20)),
                           ('Iq_outside',lambda:native.evaluate(0,83,0,20)),
                           ('speed_outside',lambda:native.evaluate(0,0,0,20,61)),
                           ('temperature_outside',lambda:native.evaluate(0,0,0,121)),
                           ('variable_PM_T',lambda:native.electrical_rhs([0,0],[0,0],0,20,0,.01))]:
        try:operation()
        except ValueError as exc:check('reject_'+name,True,reason=str(exc))
        else:check('reject_'+name,False)
    bad=synthetic();bad.coefficients=bad.coefficients.copy();bad.coefficients[:,1]=-3.2
    bn=NativeMap(backend,bad)
    try:bn.evaluate(0,0,0,20)
    except ValueError as exc:check('reject_nonpositive_Hessian',True,reason=str(exc))
    else:check('reject_nonpositive_Hessian',False)
    linear=synthetic(linear=True);ln=NativeMap(backend,linear)
    id_A=1.2;iq_A=40.;w=8.;u=np.array([12.,35.]);Ld=.001;Lq=.003;psi=.35;R=.033;p=3.
    legacy_dq=np.array([(u[0]-R*id_A+p*w*Lq*iq_A)/Ld,(u[1]-R*iq_A-p*w*(Ld*id_A+psi))/Lq])
    legacy_te=1.5*p*(psi*iq_A+(Ld-Lq)*id_A*iq_A)
    le=ln.electrical_rhs([id_A,iq_A],u,.2,20,w)
    check('linear_map_old_dq_derivative_limit',np.max(abs(legacy_dq-le['dcurrent_A_s']))<1e-9)
    check('linear_map_old_torque_and_energy_limit',abs(legacy_te-le['torque_Nm'])<1e-12 and
          abs(le['magnetic_energy_J']-.75*(Ld*id_A**2+Lq*iq_A**2))<1e-12)
    pp=plant(motor);npplant=NativePlant(backend,pp)
    x=np.zeros(14)
    x[[0,4,8]]=[.01,.012,-.008];x[[1,5,9]]=[.4,-.3,.2];x[[2,6,10]]=[1,-1,.5];x[[3,7,11]]=[5,4,3]
    voltage=np.array([[.1,6.],[.2,5.],[-.1,4.]])
    a,ad=python_rhs(x,voltage,pp,200,np.full(3,20.),np.zeros(3));b,bd=npplant.rhs(x,voltage,200,[20]*3)
    check('compiled_14state_rhs_matches_python',np.max(abs(a-b))<1e-9,maximum_absolute_difference=float(np.max(abs(a-b))))
    xd=x.copy();xc=x.copy();maxstep=0
    for step in range(100):
        dt=.0001;k1=python_rhs(xd,voltage,pp,200,np.full(3,20.),np.zeros(3))[0]
        k2=python_rhs(xd+dt*k1/2,voltage,pp,200,np.full(3,20.),np.zeros(3))[0]
        k3=python_rhs(xd+dt*k2/2,voltage,pp,200,np.full(3,20.),np.zeros(3))[0]
        k4=python_rhs(xd+dt*k3,voltage,pp,200,np.full(3,20.),np.zeros(3))[0]
        xd+=dt*(k1+2*k2+2*k3+k4)/6
        xc=npplant.step(xc,voltage,200,[20]*3)
        maxstep=max(maxstep,float(np.max(abs(xd-xc))))
    check('100_sequential_RK4_steps_match_python',maxstep<1e-10,maximum_state_difference=maxstep)
    # Directional derivative of total magnetic + mechanical stored energy.
    epsilon=1e-8
    derivative=(npplant.rhs(x+epsilon*b,voltage,200,[20]*3)[1]['energy_J']-
                npplant.rhs(x-epsilon*b,voltage,200,[20]*3)[1]['energy_J'])/(2*epsilon)
    balance=bd['electrical_W']-bd['copper_W']-bd['viscous_W']-bd['load_power_W']
    check('14state_total_energy_balance',abs(derivative-balance)<1e-4,
          finite_difference_energy_rate_W=derivative,net_input_W=balance,residual_W=derivative-balance)
    testtask=task();seen=[];controller=port(pp,seen=seen)
    cr=run_one(testtask,pp,controller,backend=backend,development_only=True)
    pr=python_run(testtask,pp,port(pp),development_only=True)
    check('compiled_bulk_driver_completes',cr['completed'] and cr['native_exit_code']==0,
          completed_steps=cr['completed_steps'])
    check('bulk_driver_matches_python_v2',np.max(abs(cr['state']-pr['state']))<1e-10,
          maximum_state_difference=float(np.max(abs(cr['state']-pr['state']))))
    check('outer_sees_only_original_contract',all(set(f)=={'raw14','reference2','received3'} for f in seen))
    check('controller_public_values_are_immutable',all(isinstance(f[k],tuple) for f in seen for k in f))
    check('final_state_in_current_peak',cr['actual_dq_peak_A']==float(np.hypot(cr['state'][:,[2,6,10]],cr['state'][:,[3,7,11]]).max()))
    futureload=np.zeros(201);futureload[100:]=1e4
    other=run_one(task(load=futureload),pp,port(pp),backend=backend,development_only=True)
    check('future_load_not_visible_before_event',np.array_equal(cr['state'][:101],other['state'][:101]))
    initial=np.zeros(14);initial[[3,7,11]]=10
    low=run_one(task(21,initial=initial,true_capacity=np.ones((21,3))),pp,port(pp),backend=backend,development_only=True)
    check('actual_current_not_projected_to_capability',low['completed'] and low['actual_dq_peak_A']>=10 and
          low['actual_current_clamped'] is False and max(low['rows'][0]['applied_Iq_A'])==1)
    badport=dataclasses.replace(controller,nominal_model_sha256='WRONG_MODEL')
    try:run_one(testtask,pp,badport,backend=backend,development_only=True)
    except ValueError as exc:check('reject_nominal_model_binding_mismatch',True,reason=str(exc))
    else:check('reject_nominal_model_binding_mismatch',False)
    plants={name:plant(synthetic(psi),name) for name,psi in [('M_ref',.35),('M_new',.36)]}
    controllers={name:{key:port(p,key,gain) for key,gain in [('K_ref',2),('K_new',3)]} for name,p in plants.items()}
    four=run_four_combinations(task(21),plants,controllers,{},backend=backend,development_only=True)
    check('compiled_four_combinations_share_task',len(four['results'])==4 and all(r['completed'] for r in four['results'].values()) and
          len({r['task_sha256'] for r in four['results'].values()})==1 and four['formal_statistical_units']==0)
    try:run_four_combinations(task(21),plants,controllers,{},backend=backend,development_only=False)
    except ValueError as exc:check('formal_release_incomplete_rejected',True,reason=str(exc))
    else:check('formal_release_incomplete_rejected',False)
    spec=NominalSpec('SYNTHETIC_NOMINAL_DESIGN',(motor,)*3,(.25,)*3,(.002,)*3,(600,)*3,
        (2e7,)*3,(2e5,)*3,1e5,3000,200,20,20,(2.,)*3,(100.,)*3,(0.,)*20,(0.,)*3,0.,(.001,.003,.005,.01,.03))
    cache=build_nominal_cache(spec,backend)
    check('new_nominal_full20_cache_binding',verify_cache_binding(cache,spec,backend))
    new_spec=dataclasses.replace(spec,motors=(synthetic(.36),)*3)
    new_cache=build_nominal_cache(new_spec,backend)
    check('new_design_rebuild_changes_cache_and_dynamics',cache['nominal_model_sha256']!=new_cache['nominal_model_sha256'] and
          np.max(abs(np.asarray(cache['A20'])-new_cache['A20']))>1e-6 and cache['old_450_model_reused'] is False)
    try:verify_cache_binding(cache,new_spec,backend)
    except ValueError as exc:check('old_nominal_cache_reuse_rejected',True,reason=str(exc))
    else:check('old_nominal_cache_reuse_rejected',False)
    pp_changed=dataclasses.replace(pp,rotor_J=(.20,)*3,actual_realization_sha256='J_MINUS_20_PERCENT')
    changed=run_one(task(21),pp_changed,port(pp_changed),backend=backend,development_only=True)
    check('actual_variation_separate_from_nominal_hash',changed['nominal_model_sha256']==cr['nominal_model_sha256'] and
          changed['actual_realization_sha256']!=cr['actual_realization_sha256'])
    predictions=predict(cache,np.zeros(20),[1,1,1],0)
    check('nominal_full20_predictor_is_finite',np.isfinite(predictions['state20']).all() and
          predictions['formal_G4_prediction_accepted'] is False)
    output=WORK/'validation'/args.tag;output.mkdir(parents=True,exist_ok=False)
    write_new(output/'nominal_cache_ref_synthetic.json',cache)
    write_new(output/'nominal_cache_new_synthetic.json',new_cache)
    np.save(output/'driver_state_python.npy',pr['state'],allow_pickle=False)
    np.save(output/'driver_state_cpp.npy',cr['state'],allow_pickle=False)
    result=dict(utc=utc(),status='PASS_INDEPENDENT_COMPILED_COENERGY_RK4_AND_V2_PORT_SOFTWARE_VALIDATION',
        Material_Passport=dict(mode='run/validate',type='deterministic synthetic software comparison',
            source='new isolated C++ backend vs frozen Python v2 interface',verification_status='VERIFIED'),
        tests=checks,test_count=len(checks),backend_path=str(backend.path),backend_sha256=backend.sha256,
        source_files=source_hashes(),reference_sources=[dict(path=str(D34/'g4'/name),sha256=sha(D34/'g4'/name))
            for name in ['g4_coenergy.py','g4_coenergy_v2.py','g4_fourway_driver_v2.py','g4_bridge.py']],
        maximum_electrical_difference=max(differences),maximum_electrical_energy_residual_W=max(residuals),
        maximum_RK4_state_difference=maxstep,software_outputs=str(output),
        noncopper_loss_port_integrated=False,formal_G4_tasks=0,G4_pass=False,
        scope='Synthetic algebra/domain/14-state RK4/causal callbacks only. No accepted field map, physical closed-loop verification or formal motor/controller comparison.',
        unresolved=['PM/auxiliary core loss port and frozen low-speed law',
                    'Accepted FEA coefficient sets for both independent designs',
                    'Motor-specific K_ref/K_new ports and equal tuning budget',
                    'Nominal full20 local tangent is a candidate, not yet accepted controller cache',
                    'Root-frozen resources/thermal/duties/seeds and formal 320 trajectories'],
        C_project_cache_writes=False,old_G1_G2_mutated=False)
    report=REPORTS/(args.tag+'_software_validation.json');write_new(report,result);guard()
    print('ALL_CPP_SOFTWARE_CHECKS_PASS',len(checks),'report',report,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--dll',required=True);parser.add_argument('--tag',required=True)
    main(parser.parse_args())
