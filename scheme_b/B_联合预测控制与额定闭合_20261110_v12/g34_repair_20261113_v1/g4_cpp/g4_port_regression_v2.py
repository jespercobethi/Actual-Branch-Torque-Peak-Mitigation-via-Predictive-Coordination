"""Full 6s old-input SOFTWARE regression of real policy ports, plus passive loss.

No task or motor selection, no formal G4 unit, no old interval reuse. The old
linear map is constructed analytically solely to compare plant equations.
"""
from g4_cpp_common import *
os.environ['NUMBA_CACHE_DIR']=str(WORK/'_temp/numba')
from g4_b4_input_v2 import *
from g4_loss_backend import *
from g4_actor_port_v2 import *
from g4_nominal_loss_cache import build_nominal_loss_cache,verify_nominal_loss_cache
from g4_cpp_validate_v1 import synthetic,plant as synthetic_plant
from scipy.io import loadmat
from scipy.interpolate import RegularGridInterpolator
import argparse,subprocess,time,gc


def build(tag):
    directory=WORK/'build'/tag;directory.mkdir(parents=True,exist_ok=False)
    dll=directory/'g4_regression_backend.dll'
    compiler=Path('E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe')
    command=[str(compiler),'c++','-std=c++17','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math',
             '-ffp-contract=off','-fno-exceptions','-fno-rtti','-nostdlib++',str(HERE/'g4_regression_backend.cpp'),'-o',str(dll)]
    start=time.monotonic();r=subprocess.run(command,capture_output=True,timeout=600,env=dict(os.environ),cwd=directory)
    log=directory/'compile.log';log.write_bytes(r.stdout+r.stderr)
    write_new(EVIDENCE/(tag+'_compile_receipt.json'),dict(utc=utc(),actual_exit_code=r.returncode,command=command,
        elapsed_s=time.monotonic()-start,dll=str(dll),dll_sha256=sha(dll) if dll.exists() else None,
        log=str(log),log_sha256=sha(log),source_files=source_hashes(),
        environment={k:os.environ.get(k) for k in ['TEMP','TMP','PYTHONPYCACHEPREFIX','MPLCONFIGDIR','XDG_CACHE_HOME',
                                                'NUMBA_CACHE_DIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']}))
    if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace'))
    return LossBackend(dll)


def synthetic_loss(zero=False):
    axes=[(20.,120.),(-5.,5.),(-82.,82.),(20.,50.)]
    values=np.zeros((2,2,2,2,3))
    for it,T in enumerate(axes[0]):
      for idd,id_A in enumerate(axes[1]):
       for iq,iq_A in enumerate(axes[2]):
        for iw,w in enumerate(axes[3]):
            if not zero:values[it,idd,iq,iw]=np.array([.02,.03,.01])*w*w*(1+.001*iq_A**2)*(1+.001*(T-20))
    return LossSpec(*axes,values,dict(evidence='SYNTHETIC_PASSIVITY_TEST_ONLY',PM_source='synthetic',
                                    stator_core_source='synthetic auxiliary',rotor_core_source='synthetic auxiliary'))


def main(args):
    guard();checks=[];output=WORK/'validation'/args.tag;output.mkdir(parents=True,exist_ok=False)
    def check(name,condition,**detail):
        checks.append(dict(name=name,passed=bool(condition),**detail))
        if not condition:
            write_new(output/'failure.json',dict(utc=utc(),tests=checks))
            raise AssertionError(name)
    backend=build(args.tag)
    loss=synthetic_loss();native=NativeLoss(backend,loss)
    interp=RegularGridInterpolator((loss.temperatures_C,loss.id_A,loss.iq_A,loss.omega_rad_s),loss.values_W)
    max_loss_diff=0.
    for w in [-50,-20,-1,0,1,20,50]:
        r=native.evaluate(80,1,40,w)
        factor=min(1,(abs(w)/20)**2);expected=interp([[80,1,40,max(abs(w),20)]])[0]*factor
        max_loss_diff=max(max_loss_diff,float(np.max(abs(expected-np.array([r['PM_eddy_W'],r['stator_core_aux_W'],r['rotor_core_aux_W']])))))
        check('passive_loss_sign_and_ledger_w_'+str(w),r['passive_drag_torque_Nm']*w>=0 and
              abs(r['mechanical_dissipation_W']-r['total_noncopper_W'])<1e-10)
    check('compiled_loss_grid_matches_independent_interpolator',max_loss_diff<1e-9,maximum_difference_W=max_loss_diff)
    check('low_speed_drag_continuous_at_zero',abs(native.evaluate(80,1,40,1e-8)['passive_drag_torque_Nm'])<1e-7 and
          native.evaluate(80,1,40,0)['passive_drag_torque_Nm']==0)
    for name,call in [('high_speed',lambda:native.evaluate(20,0,0,51)),
                      ('current',lambda:native.evaluate(20,6,0,1)),
                      ('moving_torque_double_count',lambda:NativeLoss(backend,dataclasses.replace(loss,MovingTorque_consumed_by_plant=True)))]:
        try:call()
        except ValueError as exc:check('loss_reject_'+name,True,reason=str(exc))
        else:check('loss_reject_'+name,False)
    m=synthetic();m.domain['iq_A']=[-82,82];p=synthetic_plant(m)
    dissipative=NativeDissipativePlant(backend,p,(loss,)*3)
    x=np.zeros(14);x[[0,4,8]]=[.01,.012,-.008];x[[1,5,9]]=[.4,-.3,.2]
    x[[2,6,10]]=[1,-1,.5];x[[3,7,11]]=[5,4,3];u=np.array([[.1,6],[.2,5],[-.1,4]])
    dx,d=dissipative.rhs(x,u,200,[20]*3)
    eps=1e-8
    derivative=(dissipative.rhs(x+eps*dx,u,200,[20]*3)[1]['energy_J']-
                dissipative.rhs(x-eps*dx,u,200,[20]*3)[1]['energy_J'])/(2*eps)
    net=d['electrical_W']-d['copper_W']-d['viscous_W']-d['load_power_W']-d['total_noncopper_W']
    check('full_energy_ledger_with_passive_loss',abs(derivative-net)<1e-4,residual_W=derivative-net,
          total_noncopper_W=d['total_noncopper_W'])
    _,d0=dissipative.base.rhs(x,u,200,[20]*3)
    check('mechanical_b_c_bbeta_not_double_counted',d['viscous_W']==d0['viscous_W'])
    kp,ki,wc=matched_pi_gains((m,)*3,backend)
    spec=NominalSpec('SYNTHETIC_LOSS_PORT',(m,)*3,p.rotor_J,p.b,p.N,p.k,p.c,p.Jbeta,p.bbeta,p.bus_V,
        20,20,kp,ki,(0.,)*20,(0.,)*3,0.,(.001,.005,.01,.02,.03))
    loss_cache=build_nominal_loss_cache(spec,(loss,)*3,backend)
    base_cache=build_nominal_cache(spec,backend)
    check('nominal_cache_includes_same_passive_loss_physics',verify_nominal_loss_cache(loss_cache,spec,(loss,)*3,backend) and
          np.max(abs(np.asarray(loss_cache['A20'])-base_cache['A20']))>1e-4 and
          loss_cache['nominal_model_sha256']!=base_cache['nominal_model_sha256'])
    write_new(output/'synthetic_loss_nominal_cache.json',loss_cache)
    write_new(output/'synthetic_loss_spec.json',loss.to_dict())
    print('PASSIVE_LOSS_CHECKS_PASS',len(checks),flush=True)

    source=read_b4(args.input)
    if source['n']!=60001:raise ValueError('FULL_6S_60000_STEP_INPUT_REQUIRED')
    metadata=loadmat(Path(args.input).with_name(Path(args.input).stem+'_metadata.mat'),simplify_cells=True)
    cfg=metadata['cfg'];nom=cfg['controller'];params=source['params']
    def triples(name):return tuple(map(float,np.asarray(nom[name]).ravel()))
    maps=tuple(linear_map(triples('Rs')[j],triples('Ld')[j],triples('Lq')[j],triples('psi')[j],float(nom['p']),
                          'NOMINAL_MF_LINEAR_REGRESSION_'+str(j)) for j in range(3))
    kp,ki,wc=matched_pi_gains(maps,backend,template=params)
    nodes=tuple(read(ROOT.parent/'G1_控制性能修复_20261109_v3/config/frozen_algorithm.json')['nodes_s'])
    nominal_spec=NominalSpec('OLD_ANALYTIC_LINEAR_SOFTWARE_ONLY',maps,triples('J'),triples('b'),triples('N'),triples('k'),triples('c'),
        float(nom['Jbeta']),float(nom['bbeta']),float(nom['Udc']),20,20,kp,ki,(0.,)*20,(0.,)*3,0.,nodes)
    # Exactly zero noncopper loss is the old analytic Mf software model only.
    zero_loss=LossSpec((20.,),(-200.,200.),(-200.,200.),(1.,10000.),np.zeros((1,2,2,2,3)),
        dict(evidence='OLD_MF_SOFTWARE_REGRESSION_ZERO_NONCOPPER_ONLY',real_motor_loss=False))
    cache=build_nominal_loss_cache(nominal_spec,(zero_loss,)*3,backend)
    write_new(output/'old_linear_nominal_cache_new_full20.json',cache)
    actual=source['true'];actual_maps=tuple(linear_map(actual[j],actual[3+j],actual[6+j],actual[9+j],actual[27],
        'ACTUAL_LINEAR_STAND_IN_'+str(j)) for j in range(3))
    paired=Plant(actual_maps,tuple(actual[12:15]),tuple(actual[15:18]),tuple(actual[18:21]),tuple(actual[21:24]),tuple(actual[24:27]),
        float(actual[28]),float(actual[29]),float(actual[30]),'OLD_B4_SOFTWARE_RESOURCES',canonical_hash([model_dict(m) for m in actual_maps]),
        nominal_spec.motor_design_id,cache['nominal_model_sha256'],canonical_hash(actual.tolist()),
        'OLD_B4_31_PARAMETERS_SOFTWARE_REGRESSION_ONLY')
    task=task_from_b4(source)
    actor_receipt=read(args.actors)
    profiles={r['policy']:r for r in actor_receipt['profiles']}
    summaries=[]
    backend.lib.g4_linear_replay.argtypes=[D,D,D,D,D,ct.c_double,ct.c_int32,ct.c_int32,D]
    backend.lib.g4_linear_replay.restype=ct.c_int
    for policy in ['policy0_window','risk_s45_e1000_a10']:
        entry=profiles[policy]
        if sha(entry['dll'])!=entry['sha256']:raise ValueError('ACTOR_DLL_HASH_MISMATCH')
        adapter=NominalActorPort(nominal_spec,cache,backend,entry['dll'],policy,
            tuning_budget_sha256='SOFTWARE_REGRESSION_FIXED_SCALE1_NO_SELECTION',nominal_losses=(zero_loss,)*3)
        begin=time.monotonic();print('FULL_6S_POLICY_START',policy,flush=True)
        result=run_one_with_loss(task,paired,adapter.port,(zero_loss,)*3,backend=backend,development_only=True,
            substeps=source['substeps'],friction_profile=source['friction'])
        elapsed=time.monotonic()-begin
        # Always preserve failed raw runs before testing success.
        folder=output/policy;folder.mkdir()
        for name,key in [('state','state'),('voltage','voltage'),('requested','requested'),('applied','applied'),('ledger','native_ledger')]:
            np.save(folder/(name+'.npy'),result[key],allow_pickle=False)
        np.save(folder/'outer_packets.npy',np.asarray([r['packet'] for r in adapter.history]),allow_pickle=False)
        check(policy+'_full_60000_steps_complete',result['completed'] and len(result['state'])==60001,
              failure=result['failure'],elapsed_s=elapsed)
        replay=np.zeros((60001,14));true=array(actual);voltage=array(result['voltage']);load=array(source['load']);friction=array(source['friction']);x0=array(source['x0'])
        backend.check(backend.lib.g4_linear_replay(ptr(true),ptr(x0),ptr(voltage),ptr(load),ptr(friction),source['dt'],source['substeps'],source['n'],ptr(replay)))
        maxdiff=float(np.max(abs(replay-result['state'])))
        np.save(folder/'old_linear_equation_same_voltage_replay.npy',replay,allow_pickle=False)
        check(policy+'_full_linear_plant_same_voltage_replay',maxdiff<1e-6,maximum_state_difference=maxdiff)
        current=np.hypot(result['state'][:,[2,6,10]],result['state'][:,[3,7,11]])
        check(policy+'_final_state_metrics_and_no_actual_projection',result['actual_dq_peak_A']==float(current.max()) and not result['actual_current_clamped'])
        check(policy+'_actual_applied_current_respects_true_cap',np.all(abs(result['applied'])<=source['true_capacity'][:-1]+1e-10))
        check(policy+'_source_public_contract',all(set(r['public'])=={'raw14','reference2','received3'} for r in adapter.history))
        check(policy+'_linear_full_inverse_matches_old_conversion',np.max(abs(result['requested'][::10]-
            np.asarray([r['packet'][:3] for r in adapter.history])/(adapter.params[:3]*adapter.params[24:27])))<1e-8)
        summary=dict(policy=policy,numerically_completed=True,physical_validation=False,steps=60000,outer_updates=len(adapter.history),
            elapsed_s=elapsed,maximum_same_voltage_linear_replay_state_difference=maxdiff,
            beta_RMSE_deg=float(np.sqrt(np.mean((result['state'][:,12]-source['reference'])**2))*180/math.pi),
            final_beta_error_deg=float(abs(result['state'][-1,12]-source['reference'][-1])*180/math.pi),
            actual_dq_peak_A=result['actual_dq_peak_A'],max_actual_branch_torque_Nm=float(np.max(abs(result['native_ledger'][:,:3]))),
            maximum_voltage_norm_V=float(np.max(np.linalg.norm(result['voltage'],axis=2))),
            nominal_model_sha256=result['nominal_model_sha256'],actual_realization_sha256=result['actual_realization_sha256'],
            actual_field_model_sha256=result['motor_model_sha256'],task_sha256=result['task_sha256'],physical_task_sha256=result['physical_task_sha256'],
            provenance=adapter.provenance(),raw_directory=str(folder),performance_acceptance_evaluated=False)
        summaries.append(summary);write_new(folder/'summary.json',summary)
        print('FULL_6S_POLICY_PASS',policy,'elapsed_s',round(elapsed,3),'replay_maxdiff',maxdiff,flush=True)
        del result,replay,adapter;gc.collect()
    report=dict(utc=utc(),status='PASS_FULL_6S_ORIGINAL_POLICY_PORTS_NEW_NOMINAL_CACHE_AND_PASSIVE_LOSS_SOFTWARE_REGRESSION',
        Material_Passport=dict(mode='run/validate',type='deterministic software regression',verification_status='VERIFIED'),
        tests=checks,test_count=len(checks),policies=summaries,source_files=source_hashes(),
        old_input=dict(path=source['source'],sha256=source['source_sha256'],scope='PREVIOUS_CALIBRATION_INPUT_SOFTWARE_ONLY',
            old_450_cache_reused=False,nominal_parameter_group_used_as_explicit_template=True),
        backend_sha256=backend.sha256,actor_compile_receipt=str(args.actors),actor_compile_receipt_sha256=sha(args.actors),
        passive_loss_schema='B_G4_PASSIVE_NONCOPPER_LOSS_GRID_V1',MovingTorque_consumed_by_plant=False,
        additional_10W_mechanical_torque_added=False,formal_G4_tasks=0,new_independent_statistical_units=0,G4_pass=False,
        physical_FEA_map_accepted=False,quality_gate_or_performance_gate_pass_claimed=False,
        caveats=['Full20 predictor is local nominal tangent and needs declared accuracy acceptance',
                 'PI integral estimate Rnom*i is an explicit reduced predictor assumption',
                 'Nonlinear torque inverse monotonicity requires field-map acceptance beyond 17 runtime checks',
                 'Low-speed passive loss law is a conditional model, not measured identification',
                 'Old linear map random Ld/Lq/psi used only to verify old equations; not applied to new FEA maps',
                 'Real full negative current coverage and final independent M_new remain pending'],
        raw_files=[dict(path=str(q),sha256=sha(q),bytes=q.stat().st_size) for q in output.rglob('*') if q.is_file()],
        environment={k:os.environ.get(k) for k in ['TEMP','TMP','PYTHONPYCACHEPREFIX','MPLCONFIGDIR','XDG_CACHE_HOME',
                                                'NUMBA_CACHE_DIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']})
    path=REPORTS/(args.tag+'_software_regression.json');write_new(path,report);guard()
    print('ALL_FULL_PORT_SOFTWARE_CHECKS_PASS',len(checks),path,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);p.add_argument('--input',required=True);p.add_argument('--actors',required=True)
    main(p.parse_args())
