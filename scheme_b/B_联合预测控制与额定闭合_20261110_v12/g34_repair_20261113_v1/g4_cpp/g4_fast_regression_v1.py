"""Profile wrapper cost, verify fast/slow 6s equality, then test full-H PI."""
from g4_fast_ports_v1 import *
from g4_loss_backend import *
from g4_loss_driver_fast_v1 import run_one_with_loss_fast
from g4_b4_input_v2 import *
from g4_nominal_cache import NominalSpec as LegacySpec
from g4_nominal_loss_cache import build_nominal_loss_cache as legacy_cache
from g4_nominal_cache_fullH_v1 import NominalSpec as FullHSpec
from g4_nominal_loss_cache_fullH_v1 import build_nominal_loss_cache as fullH_cache
from g4_cpp_validate_v1 import main as kernel_validation
from types import SimpleNamespace
import argparse,gc


def from_cache_spec(data,cls):
    d=dict(data);d['motors']=tuple(model_from_dict(m) for m in d['motors'])
    return cls(**d)


def loss_from_dict(d):return LossSpec(**{k:d[k] for k in LossSpec.__dataclass_fields__})


def actual_plant(source,nominal_spec,cache):
    actual=source['true'];maps=tuple(linear_map(actual[j],actual[3+j],actual[6+j],actual[9+j],actual[27],
        'ACTUAL_LINEAR_STAND_IN_'+str(j)) for j in range(3))
    return Plant(maps,tuple(actual[12:15]),tuple(actual[15:18]),tuple(actual[18:21]),tuple(actual[21:24]),tuple(actual[24:27]),
        float(actual[28]),float(actual[29]),float(actual[30]),'OLD_B4_SOFTWARE_RESOURCES',canonical_hash([model_dict(m) for m in maps]),
        nominal_spec.motor_design_id,cache['nominal_model_sha256'],canonical_hash(actual.tolist()),'OLD_B4_31_PARAMETERS_SOFTWARE_REGRESSION_ONLY')


def main(a):
    guard();backend=LossBackend(a.dll);old_report=read(a.old_report)
    kernel_validation(SimpleNamespace(dll=a.dll,tag=a.tag+'_kernel'))
    out=WORK/'validation'/a.tag;out.mkdir(parents=True,exist_ok=False);checks=[]
    def check(name,condition,**details):
        checks.append(dict(name=name,passed=bool(condition),**details))
        if not condition:
            write_new(out/'failure.json',dict(tests=checks))
            raise AssertionError(name)
    old_root=Path(old_report['policies'][0]['raw_directory']).parent
    old_cache=read(old_root/'old_linear_nominal_cache_new_full20.json')
    spec=from_cache_spec(old_cache['nominal_input'],LegacySpec)
    losses=tuple(loss_from_dict(d) for d in old_cache['passive_loss_specs'])
    source=read_b4(old_report['old_input']['path']);task=task_from_b4(source)
    new_cache=legacy_cache(spec,losses,backend);write_new(out/'fast_legacy_gain_nominal_cache.json',new_cache)
    paired=actual_plant(source,spec,new_cache)
    actors={r['policy']:r['dll'] for r in read(a.actors)['profiles']}
    # One original 6s execution with nested timing instrumentation, unchanged math.
    old_backend=LossBackend(read(EVIDENCE/'g4_port_regression_v2_20261113a_compile_receipt.json')['dll'])
    slow=NominalActorPort(spec,old_cache,old_backend,actors['policy0_window'],'policy0_window',
        tuning_budget_sha256='SOFTWARE_PROFILING_NO_SELECTION',nominal_losses=losses)
    counters=dict(outer=0.,PI=0.,map_outer=0.,map_PI=0.,native_run=0.)
    phase={'name':None}
    for m in slow.maps:
        original=m.electrical_rhs
        def electric(*args,_f=original,**kw):
            t=time.perf_counter()
            try:return _f(*args,**kw)
            finally:counters['map_outer']+=time.perf_counter()-t
        m.electrical_rhs=electric
        original_field=m.evaluate
        def evaluate(*args,_f=original_field,**kw):
            t=time.perf_counter()
            try:return _f(*args,**kw)
            finally:counters['map_PI']+=time.perf_counter()-t
        m.evaluate=evaluate
    def timed_outer(public,state):
        t=time.perf_counter()
        try:return slow.outer(public,state)
        finally:counters['outer']+=time.perf_counter()-t
    def timed_current(raw,reference,state,dt,bus):
        t=time.perf_counter()
        try:return slow.current(raw,reference,state,dt,bus)
        finally:counters['PI']+=time.perf_counter()-t
    original_run=old_backend.lib.g4_loss_run
    def native_run(*args):
        t=time.perf_counter()
        try:return original_run(*args)
        finally:counters['native_run']+=time.perf_counter()-t
    old_backend.lib.g4_loss_run=native_run
    start=time.perf_counter();print('SLOW_PROFILE_6S_START',flush=True)
    slow_result=run_one_with_loss(task,actual_plant(source,spec,old_cache),
        dataclasses.replace(slow.port,outer=timed_outer,current=timed_current),losses,backend=old_backend,
        development_only=True,substeps=source['substeps'],friction_profile=source['friction'])
    total=time.perf_counter()-start
    old_backend.lib.g4_loss_run=original_run
    old_state=np.load(old_root/'policy0_window/state.npy',allow_pickle=False)
    check('profile_instrumentation_preserves_old_6s_state',slow_result['completed'] and np.max(abs(slow_result['state']-old_state))<1e-9)
    profile=dict(total_s=total,nominal_map_from_outer_s=counters['map_outer'],outer_other_s=counters['outer']-counters['map_outer'],
        nominal_map_from_PI_s=counters['map_PI'],PI_other_s=counters['PI']-counters['map_PI'],
        compiled_physics_RK4_and_dispatch_s=counters['native_run']-counters['outer']-counters['PI'],
        setup_and_postprocess_recording_s=total-counters['native_run'],native_body_including_callbacks_s=counters['native_run'])
    write_new(out/'slow_timing_profile.json',profile);print('SLOW_PROFILE_PASS',profile,flush=True)
    del slow_result,slow;gc.collect()
    results=[]
    for policy in ['policy0_window','risk_s45_e1000_a10']:
        fast=FastNominalActorPort(spec,new_cache,backend,actors[policy],policy,
            tuning_budget_sha256='SOFTWARE_FAST_EQUALITY_NO_SELECTION',nominal_losses=losses)
        start=time.perf_counter();print('FAST_LEGACY_6S_START',policy,flush=True)
        r=run_one_with_loss_fast(task,paired,fast.port,losses,backend=backend,development_only=True,
            substeps=source['substeps'],friction_profile=source['friction'])
        elapsed=time.perf_counter()-start;old_state=np.load(old_root/policy/'state.npy',allow_pickle=False)
        diff=float(np.max(abs(r['state']-old_state)))
        check(policy+'_fast_slow_6s_state_equivalence',r['completed'] and diff<1e-7,maximum_state_difference=diff,failure=r['failure'])
        old_voltage=np.load(old_root/policy/'voltage.npy',allow_pickle=False)
        udiff=float(np.max(abs(r['voltage']-old_voltage)))
        check(policy+'_fast_slow_voltage_equivalence',udiff<1e-7,maximum_voltage_difference=udiff)
        timing=fast.timings();timing.update(total_s=elapsed,native_body_s=r['native_run_elapsed_s'],
            physical_RK4_loss_and_dispatch_s=r['native_run_elapsed_s']-timing['outer_callback_s']-timing['nominal_PI_native_s'],
            setup_postprocess_recording_s=elapsed-r['native_run_elapsed_s'])
        check(policy+'_all_60000_PI_updates_native',timing['nominal_PI_calls']==60000)
        folder=out/('fast_legacy_'+policy);folder.mkdir()
        for name in ['state','voltage','requested','applied','native_ledger']:np.save(folder/(name+'.npy'),r[name],allow_pickle=False)
        write_new(folder/'timing.json',timing)
        results.append(dict(policy=policy,PI_gain_rule='legacy_q_scalar',timing=timing,maximum_state_difference=diff,
            maximum_voltage_difference=udiff,actual_dq_peak_A=r['actual_dq_peak_A'],completed=True,provenance=fast.provenance()))
        print('FAST_LEGACY_6S_PASS',policy,'total',elapsed,'native',r['native_run_elapsed_s'],'maxdiff',diff,flush=True)
        del r,fast;gc.collect()
    # Full-H is a separately identified common PI change, not a speedup claim.
    full_spec=from_cache_spec(old_cache['nominal_input'],FullHSpec)
    full_cache=fullH_cache(full_spec,losses,backend);write_new(out/'full_H_nominal_cache.json',full_cache)
    check('full_H_rule_has_distinct_nominal_model_identity',full_cache['nominal_model_sha256']!=new_cache['nominal_model_sha256'])
    full_plant=actual_plant(source,full_spec,full_cache)
    for policy in ['policy0_window','risk_s45_e1000_a10']:
        fast=FastNominalActorPort(full_spec,full_cache,backend,actors[policy],policy,
            tuning_budget_sha256='SOFTWARE_FULL_H_COMMON_RULE_NO_SELECTION',nominal_losses=losses)
        start=time.perf_counter();print('FULL_H_6S_START',policy,flush=True)
        r=run_one_with_loss_fast(task,full_plant,fast.port,losses,backend=backend,development_only=True,
            substeps=source['substeps'],friction_profile=source['friction'])
        elapsed=time.perf_counter()-start
        check(policy+'_full_H_6s_completes',r['completed'] and len(r['state'])==60001,failure=r['failure'])
        folder=out/('full_H_'+policy);folder.mkdir()
        for name in ['state','voltage','requested','applied','native_ledger']:np.save(folder/(name+'.npy'),r[name],allow_pickle=False)
        summary=dict(policy=policy,PI_gain_rule='full_H_nominal_current_state',elapsed_s=elapsed,timings=fast.timings(),
            actual_Id_range_A=r['actual_Id_range_A'],actual_dq_peak_A=r['actual_dq_peak_A'],provenance=fast.provenance(),
            completed=True,nominal_model_sha256=r['nominal_model_sha256'],physical_validation=False)
        write_new(folder/'summary.json',summary);results.append(summary)
        print('FULL_H_6S_PASS',policy,'total',elapsed,'Id',r['actual_Id_range_A'],flush=True)
        del r,fast;gc.collect()
    # Cross-coupled local H with the scale supplied by the audit; software only.
    coupled=CoenergyMap([(1,0,0,'cos'),(2,0,0,'cos'),(0,2,0,'cos'),(1,1,0,'cos')],
        [[.35,.00108/2,.003/2,-.00047]],[20],[0,0],[1,1],
        dict(id_A=[-10,10],iq_A=[-82,82],temperature_C=[20,20],omega_rad_s=[-60,60],dq_norm_max_A=83,minimum_differential_inductance_H=.0001),
        3,.033,metadata=dict(evidence='SYNTHETIC_CROSS_HESSIAN_SCALE_TEST_ONLY'))
    kp,ki,wc=matched_pi_gains((coupled,)*3,backend)
    cross_spec=dataclasses.replace(full_spec,motor_design_id='SYNTHETIC_CROSS_H_ONLY',motors=(coupled,)*3,
        rotor_J=(.25,)*3,b=(.002,)*3,k=(2e7,)*3,c=(2e5,)*3,Jbeta=1e5,bbeta=3000,bus_V=200,kp=kp,ki=ki)
    cross_loss=LossSpec((20.,),(-10.,10.),(-82.,82.),(1.,60.),np.zeros((1,2,2,2,3)),dict(evidence='SYNTHETIC_ZERO_LOSS_ONLY'))
    cc=fullH_cache(cross_spec,(cross_loss,)*3,backend)
    cross=FastNominalActorPort(cross_spec,cc,backend,actors['policy0_window'],'CROSS_H_STEP',
        tuning_budget_sha256='SOFTWARE_NO_TUNING',nominal_losses=(cross_loss,)*3)
    x=np.zeros(14);x[[2,6,10]]=[.2,-.1,.3];x[[3,7,11]]=[5,6,7]
    iq=np.array([10.,20.,30.]);v,xi=cross.current(x,iq,None,.0001,200)
    H=coupled.evaluate(0,0,0,20).differential_H
    expected=np.array([wc[j]*H@np.array([-x[4*j+2],iq[j]-x[4*j+3]])+.0001*ki[j]*np.array([-x[4*j+2],iq[j]-x[4*j+3]]) for j in range(3)])
    check('native_full_H_PI_uses_cross_terms',np.max(abs(v-expected))<1e-10 and abs(H[0,1])>4e-4,maximum_difference=float(np.max(abs(v-expected))))
    iso=linear_map(.033,.003,.003,.35,3,'ISOTROPIC_LIMIT_ONLY');iso_spec=dataclasses.replace(cross_spec,motors=(iso,)*3,motor_design_id='ISOTROPIC_LIMIT_ONLY')
    legacy_iso=LegacySpec(**{k:getattr(iso_spec,k) for k in LegacySpec.__dataclass_fields__})
    ic=fullH_cache(iso_spec,losses,backend);lc=legacy_cache(legacy_iso,losses,backend)
    fi=FastNominalActorPort(iso_spec,ic,backend,actors['policy0_window'],'ISO_FULL_H',tuning_budget_sha256='SOFTWARE',nominal_losses=losses)
    li=FastNominalActorPort(legacy_iso,lc,backend,actors['policy0_window'],'ISO_LEGACY',tuning_budget_sha256='SOFTWARE',nominal_losses=losses)
    vi,zi=fi.current(x,iq,None,.0001,200);vl,zl=li.current(x,iq,None,.0001,200)
    check('isotropic_linear_full_H_reduces_to_original_scalar_rule',np.max(abs(vi-vl))<1e-12 and np.max(abs(zi-zl))<1e-12)
    report=dict(utc=utc(),status='PASS_FAST_KERNEL_ORIGINAL_PORT_6S_EQUALITY_AND_SEPARATE_FULL_H_COMMON_PI',
        tests=checks,test_count=len(checks),slow_timing=profile,results=results,backend_sha256=backend.sha256,
        source_files=source_hashes(),old_report=str(a.old_report),old_report_sha256=sha(a.old_report),
        unchanged_physical_dt_s=.0001,unchanged_steps=60000,all_actual_states_retained=True,
        current_domain_checks_preserved=True,physical_current_clamping=False,
        full_H_gain_rule='wc*H_nom(current measured Id/Iq,theta,Tnom); Ki=wc*Rnom(Tw)*I',
        full_H_nominal_cache_rebuilt=True,formal_G4_tasks=0,new_independent_units=0,G4_pass=False,
        physical_FEA_map_accepted=False,raw_directory=str(out),
        limitation='Only analytic old-linear and synthetic cross-H software tests. Actual nonlinear FEA map/domain and D/C remain pending.')
    path=REPORTS/(a.tag+'_regression.json');write_new(path,report);guard();print('FAST_AND_FULL_H_REGRESSION_PASS',len(checks),path,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);p.add_argument('--dll',required=True);p.add_argument('--old-report',required=True);p.add_argument('--actors',required=True)
    main(p.parse_args())
