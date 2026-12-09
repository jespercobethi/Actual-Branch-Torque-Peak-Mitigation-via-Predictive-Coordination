"""Execute and audit the unchanged eight-case signed ±200 rpm extension after static qualification."""
import argparse
import importlib
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import W34, guard, read, utc
from g4_audit_native_setup_readback_v3 import block, native_setting, numeric_units
from g4_collect_native_queue_v3 import difference
from g4_native_evidence_two_speed_v1 import signed_loss_case
from g4_native_queue_runner_v3 import (CONTROL, GIB, WORK, available_to_start, check_sources,
                                     live_resources, previous_attempt, source, write_new)
from g4_native_storage_plan_v3 import combine, footprint
from g4_staggered_close_static_v1 import authority

HERE=Path(__file__).resolve().parent
EVIDENCE=WORK/'evidence_v3'
GROUPS=('extra_signed200_coarse','extra_signed200_fine')
COMPONENTS=('stator_core_W','rotor_core_W')


def check_saved(job):
    receipt=read(job['native_result'])
    params=read(job['params']['path'])
    dt=params['dt_s']; point,=params['points']; rpm=point['rpm']; stop=.08*500/abs(rpm)
    pathname=Path(receipt['project'])
    assert source(pathname)['sha256'] == receipt['project_sha256']
    text=pathname.read_text(encoding='utf-8-sig')
    mesh=block(text,'MeshOperations')
    assert numeric_units(block(mesh,'MotorLength'),'MaxLength','mm')==params['steel_mm']
    assert numeric_units(block(mesh,'AirgapLength'),'MaxLength','mm')==params['gap_mm']
    assert native_setting(block(mesh,'CylindricalGap1'),'UseBandMappingAngle')=='false'
    setup=block(block(text,'SolveSetups'),'G4Signed500')
    assert numeric_units(setup,'TimeStep','s')==dt and numeric_units(setup,'StopTime','s')==stop
    assert native_setting(setup,'UseAdaptiveTimeStep')=='false'
    assert native_setting(setup,'TimeIntegrationMethod')=='0'
    assert float(native_setting(setup,'NonlinearSolverResidual'))==1e-7
    motion=re.findall(r"^\s*'Angular Velocity'='([^']+)rpm'\s*$",text,re.M)
    assert [float(v) for v in motion]==[rpm]
    for name, unit, expected in [('G4_Id','A',point['id_A']),('G4_Iq','A',point['iq_A']),('G4_fe','Hz',3*rpm/60)]:
        values=re.findall(r"^\s*VariableProp\('"+name+r"', 'UD', '', '([^']+)"+unit+r"'\)\s*$",text,re.M)
        assert [float(v) for v in values]==[expected]
    profiles=[]
    for p in sorted(pathname.with_suffix('.aedtresults').rglob('*.profile')):
        raw=p.read_text(encoding='utf-8-sig')
        hpc=[x for x in raw.splitlines() if "ProfileItem('HPC Settings'" in x]
        refine=[x for x in raw.splitlines() if "ProfileItem('  Manual Refine'" in x]
        assert len(hpc)==len(refine)==1
        cores=int(re.search(r"Cores\\',\s*(\d+)",hpc[0]).group(1))
        triangles=int(re.search(r"Triangles\\',\s*(\d+)",refine[0]).group(1))
        assert cores==1 and triangles>0
        profiles.append(dict(source=source(p),native_cores=cores,initial_triangles=triangles))
    assert len(profiles)==1
    return dict(label=job['label'],rpm=rpm,dt_s=dt,stop_s=stop,project=source(pathname),profiles=profiles,
                original_motion_and_current_axes_checked=True)


def create_view(plan_path, out):
    pilot=read(plan_path)
    accepted=read(pilot['accepted_500rpm']['path'])
    prior_view=read(accepted['execution_view']['path'])
    assert pilot['schema']=='B_G4_PROSPECTIVE_TWO_SPEED_NATIVE_WITNESS_V1'
    assert accepted['same_threshold_pass'] and accepted['complete_numeric_cases']==8
    assert not accepted['continuous_domain_bound'] and not pilot['full_map_or_thermal_release']
    sources=prior_view['source_manifest']+pilot['new_worker_sources']+[pilot['accepted_500rpm'],accepted['execution_view']]
    check_sources(sources+prior_view['independently_reused_sources'])
    # Derive a separate queue module. The frozen 500-rpm evidence and runner stay unchanged.
    base=HERE/'g4_native_queue_runner_v4.py'
    assert source(base) in prior_view['source_manifest']
    child=HERE/'g4_native_queue_runner_two_speed_v1.py'
    code=base.read_text(encoding='utf-8-sig')
    before='from g4_native_evidence_v4 import signed_loss_case, source, write_new'
    assert code.count(before)==1
    code=code.replace(before,'from g4_native_evidence_two_speed_v1 import signed_loss_case, source, write_new')
    compile(code,str(child),'exec')
    if child.exists():
        assert child.read_text(encoding='utf-8-sig')==code
    else:
        with child.open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(code)
    original=[]
    for job in prior_view['jobs']:
        r=previous_attempt(job)
        assert r[0]=='COMPLETED'
        old=signed_loss_case(Path(job['native_result']),Path(job['watchdog_result']))
        assert old in accepted['cases'] and old['finite_case_numeric_pass']
        original.append(dict(case=old,saved_setup=check_saved(job),receipts=r[1]))
    assert len(original)==8
    jobs=pilot['jobs']
    assert len(jobs)==8 and {j['group'] for j in jobs}==set(GROUPS)
    expected={(m,r,dt) for m in (20,21) for r in (-200,200) for dt in (.00025,.000125)}
    actual=set()
    for job in jobs:
        check_sources([job['params'],job['watchdog'],job['source_paired_500rpm_parameters']])
        p=read(job['params']['path']);pt,=p['points']
        actual.add((job['tilt_deg'],pt['rpm'],p['dt_s']))
        assert (p['temperature_C'],pt['id_A'],pt['iq_A'],p['steel_mm'],p['gap_mm'],p['native_cores'])==(120,0,82,5,.5,1)
    assert actual==expected
    release=dict(prior_view,utc=utc(),jobs=jobs,groups={g:4 for g in GROUPS},
        source_manifest=sources+[source(p) for p in (plan_path,child,Path(__file__))],
        original_accepted_500rpm=original,prior_second_speed_plan=source(plan_path),queue_runner=source(child),
        requires_static_map_receipt=True,finite_two_speed_pilot_only=True,formal_G4_release=False,G4_pass=False)
    write_new(out,release)
    print('G4_SIGNED200_VIEW_VALIDATED eight_prior_native_setups_eight_new_jobs',out,flush=True)


def execute(view_path, map_result_path, tag, result_path):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag) and not (CONTROL/'active.lock').exists()
    view, static=map(read,(view_path,map_result_path))
    assert static['schema']=='B_G4_STAGGERED_MAP_VALIDATION_V1' and static['static_map_pass'] and static['independent_holdout_pass']
    check_sources([static['coefficient_lock'],static['source'],static['frozen_coordinates']]+view['source_manifest'])
    lock=read(static['coefficient_lock']['path'])
    authority(Path(static['coefficient_lock']['path']),Path(lock['sources']['plan']['path']))
    assert static['verified_model_full_hashes']==lock['model_full_hashes']
    assert all(v['passed'] for v in static['scores'].values())
    runner=importlib.import_module('g4_native_queue_runner_two_speed_v1')
    assert source(Path(runner.__file__)) == view['queue_runner']
    resource=live_resources();why,_=available_to_start(resource,resource,[])
    if why:
        raise RuntimeError(why)
    assert not (CONTROL/'pause.native_queue').exists()
    samples=[]
    for entry in view['original_accepted_500rpm']:
        case=entry['case']
        size=combine(footprint(Path(case['worker_result']['path']).parent),
                     footprint(Path(case['watchdog_result']['path']).parent))
        samples.append(size['rounded_4KiB_bytes'])
    count=sum(previous_attempt(j)[0]=='PENDING' for j in view['jobs'])
    present=footprint(W34)
    estimate=present['rounded_4KiB_bytes']+math.ceil(1.5*max(samples)*count)+4*GIB
    assert estimate+GIB <= 30*GIB
    write_new(EVIDENCE/f'{tag}_loss_admission.json',dict(utc=utc(),view=source(view_path),static_gate=source(map_result_path),
        current=present,charged_pilot_bytes=math.ceil(1.5*max(samples)*count),formal_trajectory_floor_bytes=4*GIB,
        subtotal_bytes=estimate,hard_budget_bytes=30*GIB,remaining_native_slots=1,whole_G4_admitted=False))
    for group in GROUPS:
        jobs=[job for job in view['jobs'] if job['group']==group]
        assert len(jobs)==4
        states=[previous_attempt(job)[0] for job in jobs]
        assert set(states)<={'PENDING','COMPLETED'}
        n=states.count('PENDING')
        if n:
            qtag=tag+('_coarse' if group==GROUPS[0] else '_fine')
            runner.run(view_path,qtag,[group],workers=1,max_new=n)
            assert read(CONTROL/qtag/'result.json')['stop_reason'] is None
        for job in jobs:
            assert runner.audit_completed_job(job)['passed']
            check_saved(job)
    old={(r['case']['tilt_deg'],r['case']['rpm']):r['case'] for r in view['original_accepted_500rpm']
         if r['case']['time_step_s']==.00005}
    cases=[dict(case=signed_loss_case(Path(j['native_result']),Path(j['watchdog_result'])),saved_setup=check_saved(j)) for j in view['jobs']]
    lookup={(r['case']['tilt_deg'],r['case']['rpm'],r['case']['time_step_s']):r['case'] for r in cases}
    temporal=[];shape=[]
    w0,w1=(s*math.pi/30 for s in (200,500))
    for m in (20,21):
        for sign in (-1,1):
            fine,coarse=lookup[m,sign*200,.000125],lookup[m,sign*200,.00025]
            temporal.append(difference(coarse,fine))
            out={}
            for component in COMPONENTS:
                p0=fine['samples'][component]['mean'];p1=old[m,sign*500]['samples'][component]['mean']
                b=(p1/w1-p0/w0)/(w1-w0);a=p0/w0-b*w0
                out[component]=dict(a_W_per_rad_s=a,b_W_per_rad_s_squared=b,p200_W=p0,p500_W=p1,
                                    coefficients_nonnegative=(min(a,b)>=0))
            shape.append(dict(tilt_deg=m,speed_sign=sign,coefficients=out,passed=all(r['coefficients_nonnegative'] for r in out.values())))
    converged=all(r['converged'] for r in temporal)
    passive=all(r['passed'] for r in shape)
    write_new(result_path,dict(schema='B_G4_NATIVE_SIGNED_SECOND_SPEED_RESULT_V1',utc=utc(),view=source(view_path),
        static_gate=source(map_result_path),cases=cases,identical_angular_resolution_pairs=temporal,
        native_two_speed_core_shape_checks=shape,eight_native_setups_verified=len(cases)==8,
        all_four_temporal_checks_pass=converged,two_speed_core_law_feasible_at_witness_only=passive,
        all_temperature_signed_current_and_Id_coverage=False,dynamic_loss_map_accepted=False,
        physical_G4_release=False,real_thermal_rating_pass=False,G4_pass=False))
    print('G4_SIGNED200_NATIVE_PILOT',len(cases),converged,passive,result_path,flush=True)
    guard()
    if not(converged and passive):
        raise SystemExit('A frozen convergence/nonnegative-law requirement failed; retain the native traces.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('plan','view','static','out'):
        p.add_argument('--'+name,type=Path,required=name=='view')
    p.add_argument('--tag')
    a=p.parse_args()
    guard()
    assert all(v is None or v.resolve().parent==EVIDENCE.resolve() for v in (a.plan,a.view,a.static,a.out))
    if a.plan:
        create_view(a.plan,a.view)
    else:
        execute(a.view,a.static,a.tag,a.out)
    guard()
