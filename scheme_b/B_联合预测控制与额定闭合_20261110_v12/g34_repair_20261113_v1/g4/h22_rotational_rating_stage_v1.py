"""Advance the chosen H22 current to real 1160 rpm native field and convergence tests."""
import argparse
import importlib
import math
from pathlib import Path
import re
import shutil
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import W34, guard, read, utc
from h22_initial_protocol_v1 import H, OMEGA, RATED, edit
from g4_native_queue_runner_v3 import (CONTROL, WORK, GIB, audit_completed_job, available_to_start,
    check_sources, live_resources, previous_attempt, source, write_new)
from g4_native_storage_plan_v3 import footprint
from g4_signed_second_speed_stage_v1 import check_saved
from g4_collect_native_queue_v3 import difference
from g4_native_evidence_v3 import raw_columns

BASE_WORKER=HERE/'g4_rotating_loss_worker_two_speed_v1.py'
BASE_WATCHDOG=HERE/'g4_loss_watchdog_two_speed_v1.py'
BASE_EVIDENCE=HERE/'g4_native_evidence_two_speed_v1.py'
BASE_RUNNER=HERE/'g4_native_queue_runner_v4.py'
WORKER=HERE/'h22_rotating_worker_v1.py'
WATCHDOG=HERE/'h22_rotating_watchdog_v1.py'
READER=HERE/'h22_rotating_evidence_v1.py'
RUNNER=HERE/'h22_rotating_runner_v1.py'
PREP=H/'h22_rotation_sources_20261119b.json'
PLAN=H/'h22_rotation_view_20261119b.json'
STOP=.08*500/1160


def prepare():
    guard()
    assert not PREP.exists()
    witness=WORK/'evidence_v3/native_second_speed_execution_view_20261119d.json'
    orig=read(witness);check_sources(orig['source_manifest'])
    for p in (BASE_WORKER,BASE_WATCHDOG,BASE_EVIDENCE,BASE_RUNNER):
        assert source(p) in orig['source_manifest'],p
    w=edit(BASE_WORKER,WORKER,[
        ('def postprocess(app,setup,folder,axis,rpm,Iq,T,dt,stop):',
         'def postprocess(app,setup,folder,axis,rpm,Id,Iq,T,dt,stop):'),
        ('assert np.max(abs(idiq[0]))<1e-3','assert np.max(abs(idiq[0]-Id))<1e-3'),
        ('rpm=rpm,id_A=0,iq_A=Iq,phase_current_peak_A=abs(Iq)',
         'rpm=rpm,id_A=Id,iq_A=Iq,phase_current_peak_A=math.hypot(Id,Iq)'),
        ('actual_Id_absmax_A=float(np.max(abs(idiq[0])))','actual_Id_binding_error_A=float(np.max(abs(idiq[0]-Id)))'),
        ('geometric_copper_total_W=1.5*R*Iq**2','geometric_copper_total_W=1.5*R*(Id**2+Iq**2)'),
        ('rpm=point[\'rpm\'];Iq=point[\'iq_A\'];assert abs(rpm) in (200,500) and abs(Iq)<=82 and point["id_A"]==0',
         "rpm=point['rpm'];Id=point['id_A'];Iq=point['iq_A'];assert rpm==1160 and Id<=0 and Iq>0 and math.hypot(Id,Iq)<=150"),
        ("APP['G4_Id']='0A';APP['G4_Iq']", "APP['G4_Id']=f'{Id}A';APP['G4_Iq']"),
        ("axis,rpm,Iq,T,dt,stop)\n    stage('PM_H_SAVED_SNAPSHOTS')","axis,rpm,Id,Iq,T,dt,stop)\n    stage('PM_H_SAVED_SNAPSHOTS')"),
        ("folder=W34/'g4/native_loss_v2'/label","folder=W34/'g4/h22_20261119_v1/rotating'/label"),
        ("folder=W34/'g4/native_loss_v2'/job['label']","folder=W34/'g4/h22_20261119_v1/rotating'/job['label']"),
        ("status='COMPLETE_SIGNED500_FINITE_LOSS_CASE'","status='COMPLETE_H22_PRESCRIBED_CURRENT_1160_CASE'"),
        ("report['status']!='COMPLETE_SIGNED500_FINITE_LOSS_CASE'","report['status']!='COMPLETE_H22_PRESCRIBED_CURRENT_1160_CASE'")])
    d=edit(BASE_WATCHDOG,WATCHDOG,[
        ('HERE=Path(__file__).resolve().parent','HERE=Path(__file__).resolve().parent\nfrom g4_memory_monitor_v1 import memory_sample'),
        ("control=W34/'g4/loss_control_v2'/label","control=W34/'g4/h22_20261119_v1/control_rotating'/label"),
        ("worker=HERE/'g4_rotating_loss_worker_two_speed_v1.py'","worker=HERE/'h22_rotating_worker_v1.py'"),
        ("progress=W34/'g4/native_loss_v2'/label","progress=W34/'g4/h22_20261119_v1/rotating'/label"),
        ("result=W34/'g4/native_loss_v2'/label","result=W34/'g4/h22_20261119_v1/rotating'/label"),
        ("read(result)['status']=='COMPLETE_SIGNED500_FINITE_LOSS_CASE'","read(result)['status']=='COMPLETE_H22_PRESCRIBED_CURRENT_1160_CASE'"),
        ('            now=time.monotonic();rows=process_snapshot();owned=descendants(rows,child.pid)\n'
         "            memory=memory_rows([r['ProcessId'] for r in owned if r['Name'].lower() in ('python.exe','ansysedt.exe','maxwell2dcomengine.exe')])\n"
         "            private=sum(r['PrivateMemorySize64'] for r in memory)",
         '            private,owned,telemetry,measurement_stop=memory_sample(child,process_snapshot,descendants,memory_rows)\n'
         "            if measurement_stop=='CHILD_EXITED':break\n"
         '            now=time.monotonic()\n'),
        ('stage_age_s=now-last_changed,private_bytes=private,completed=completed,',
         'stage_age_s=now-last_changed,private_bytes=private,completed=completed,memory_refreshes=telemetry,'),
        ("            if private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'",
         "            if measurement_stop:reason=measurement_stop\n"
         "            elif private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'")])
    e=edit(BASE_EVIDENCE,READER,[
        ('assert run["status"] == "COMPLETE_SIGNED500_FINITE_LOSS_CASE"',
         'assert run["status"] == "COMPLETE_H22_PRESCRIBED_CURRENT_1160_CASE"'),
        ('assert abs(row["rpm"]) in (200, 500) and stop == .08*500/abs(row["rpm"])',
         'assert row["rpm"] == 1160 and stop == .08*500/1160')])
    q=edit(BASE_RUNNER,RUNNER,[
        ('from g4_native_evidence_v4 import signed_loss_case, source, write_new',
         'from h22_rotating_evidence_v1 import signed_loss_case, source, write_new')])
    write_new(PREP,dict(utc=utc(),scope='Worker/evidence/guard derivative only; no field solved by preparing.',
        files=[w,d,e,q,source(Path(__file__)),source(witness)]+[source(p) for p in (
            HERE/'g4_memory_monitor_v1.py',BASE_WORKER,BASE_WATCHDOG,BASE_EVIDENCE,BASE_RUNNER)],
        machine_speed_rpm=1160,electrical_frequency_Hz=58.,steps_per_case=[800,1600],
        time_step_s=[STOP/800,STOP/1600],G4_pass=False))
    print('H22_ROTATION_WORKERS_HASHED_AND_COMPILED',PREP,flush=True)
    guard()


def select():
    guard()
    assert not PLAN.exists()
    v=H/'h22_hot_static_view_20261119a.json'
    p=read(v);j,=p['jobs']
    assert previous_attempt(j)[0]=='COMPLETED'
    a=audit_completed_job(j); assert a['passed'] and len(a['rows'])==8
    hot_saved=H/'h22_hot_static_saved_setup_20261119a.json'
    saved=read(hot_saved)
    assert len(saved['readback']['native_profiles'])==8 and saved['view']==source(v)
    t=read(p['h22_target']['path'])
    caps=t['high_power_variant']
    vlim=caps['usable_modulation_fraction_of_Vdc_over_sqrt3']*caps['minimum_DC_for_this_design_screen_V']/math.sqrt(3)
    r=next(x['rated']['phase_R_atT_ohm'] for x in read(RATED)['rotating_temperature_summaries'] if x['temperature_C']==120)
    best=[]
    for d,q in dict.fromkeys((x['id_A'],x['iq_A']) for x in a['rows']):
        points=[y for y in a['rows'] if (y['id_A'],y['iq_A'])==(d,q)]
        scalar=math.hypot(d,q)
        vals=[]
        for point in points:
            u,vq=point['lambda_dq_Wb']
            vals.append(math.hypot(r*d-3*OMEGA*vq,r*q+3*OMEGA*u)+3*OMEGA*scalar*caps['assumed_unmodelled_phase_end_leakage_H_max'])
        # Static snapshots are only a choice of trial; full rotation supplies the independent voltage/torque check.
        tr=[x['Te_Nm'] for x in points]
        best.append(dict(id_A=d,iq_A=q,Ipeak_A=scalar,static_snapshot_mean_Nm=float(np.mean(tr)),
                         static_snapshot_min_Nm=min(tr),fundamental_only_voltage_max_plus_leakage_V=float(max(vals)),
                         two_static_samples=points))
    prequalified=[c for c in best if c['static_snapshot_mean_Nm']>=192 and
                                     c['fundamental_only_voltage_max_plus_leakage_V']<=vlim-4.]
    if prequalified:
        choice=min(prequalified,key=lambda c:c['Ipeak_A'])
        basis='lowest I with 192 Nm two-angle mean and at least 4 V fundamental proxy headroom'
    else:
        choose=lambda c:(max(0.,192-c['static_snapshot_mean_Nm'])**2+
                          max(0.,c['fundamental_only_voltage_max_plus_leakage_V']-(vlim-4.))**2,c['Ipeak_A'])
        choice=min(best,key=choose)
        basis='none passed the preliminary static proxy; least squared shortfall exploratory native point only'
    stages=[
        ('hot_m1_coarse',120,1,800,5,.5),('hot_m1_fine',120,1,1600,5,.5),
        ('cold_m1_coarse',20,1,800,5,.5),('cold_m1_fine',20,1,1600,5,.5),
        ('hot_m2_fine',120,2,1600,3,.33)]
    jobs=[]
    for stage,temp,mesh,n,steel,gap in stages:
        label='h22_v20_'+stage+'_20261119b'
        f=H/('job_'+label+'.json')
        point=dict(id_A=choice['id_A'],iq_A=choice['iq_A'],rpm=1160)
        write_new(f,dict(label=label,h22_registration=p['h22_target'],purpose='H22_R1160_separate_rating_test',
                          temperature_C=temp,tilt_deg=20,points=[point],dt_s=STOP/n,steel_mm=steel,gap_mm=gap,native_cores=1))
        jobs.append(dict(kind='loss',label=label,group='h22_'+stage,tilt_deg=20,temperature_C=temp,
                         points=1,mesh_level=mesh,params=source(f),watchdog=source(WATCHDOG),
                         native_result=str(H/'rotating'/label/'worker_result.json'),
                         watchdog_result=str(H/'control_rotating'/label/'watchdog_result.json')))
    write_new(PLAN,dict(schema='B_G4_NATIVE_RESUMABLE_QUEUE_V3',utc=utc(),source_manifest=read(PREP)['files']+
        p['source_manifest']+[source(q) for q in (v,hot_saved,PREP)]+[source(j['native_result']),source(j['watchdog_result'])],
        independently_reused_sources=[],groups={j0['group']:1 for j0 in jobs},jobs=jobs,h22_target=p['h22_target'],
        indexed_selection_rule=basis,static_doe=best,selected_current_dq_A=[choice['id_A'],choice['iq_A']],
        eligible_static_proxy=bool(prequalified),early_stop_on_power_voltage_or_field_failure=True,
        formal_rate_not_released=True,real_continuous_rating_pass=False,G4_pass=False))
    print('H22_ROTATION_CASE_FROZEN',choice['id_A'],choice['iq_A'],basis,flush=True)
    guard()


def read_case(job,t):
    module=importlib.import_module(READER.stem)
    p, w = Path(job['native_result']),Path(job['watchdog_result'])
    row=module.signed_loss_case(p,w)
    saved=check_saved(job)
    rr=read(p)['points'][0]
    assert row['rpm']==saved['rpm']==1160
    samples=row['samples'];u=t['high_power_variant']; friction=t['raw_shaft_screen']['mechanical_assumption_W']
    terminal_peak=rr['ideal_terminal_voltage_vector_peak_V']
    r=row['rpm'];speed_el=3*r*math.pi/30
    # Reconstruct from original phase arrays rather than trusting the printed voltage.
    columns=raw_columns(Path(row['raw_waveform']['path']),rr['axes'],
                        np.arange(round(rr['stop_s']/rr['dt_s'])+1)*rr['dt_s'])
    phase_v=np.asarray([rr['induction_sign_to_dlambda']*columns[f'InducedVoltage(Phase{x})']+
                        rr['phase_R_total_ohm']*columns[f'InputCurrent(Phase{x})'] for x in 'ABC'])
    a=(2*phase_v[0]-phase_v[1]-phase_v[2])/3; b=(phase_v[1]-phase_v[2])/math.sqrt(3)
    mask=columns['time_s']>=rr['stop_s']/2-1e-10
    assert abs(float(np.hypot(a[mask],b[mask]).max())-terminal_peak)<1e-9
    extra=speed_el*rr['actual_dq_peak_A']*u['assumed_unmodelled_phase_end_leakage_H_max']
    voltage=terminal_peak+extra
    minbus=math.sqrt(3)*voltage/u['usable_modulation_fraction_of_Vdc_over_sqrt3']
    # Conservative shaft engineering condition; not a dynamometer output.
    core=sum(samples[k]['mean'] for k in ('stator_core_W','rotor_core_W'))
    lower=row['field_mechanical_W']-core-friction
    checks=dict(conditional_shaft_at_least_22kW=lower>=t['rated_output_W'],
        native_current_peak_below_150A=rr['actual_phase_current_absmax_A']<=u['phase_peak_A_cap'],
        minimum_dc_bus_and_8pct_modulation_headroom=minbus<=u['minimum_DC_for_this_design_screen_V'],
        field_and_saved_H_numeric=row['finite_case_numeric_pass'] and row['H_snapshot_bound']['coverage_pass'])
    return dict(case=row,setup_readback=saved,
        test_conditions={'physical_prescribed_current_not_closed_loop_inverter':True,'phase_rms_A':rr['actual_dq_peak_A']/math.sqrt(2),
            'terminal_base_peak_V':terminal_peak,'voltage_bound_with_assumed_leakage_V':voltage,
            'required_minimum_DC_for_declared_fraction_V':minbus,
            'conservative_conditional_shaft_W':lower,'conservative_conditional_shaft_Nm':lower/OMEGA,
            'field_mech_W':row['field_mechanical_W'],'core_mean_W':core,'mechanical_allowance_W':friction,
            'mean_copper_W':row['winding_geometric_mean_W'],'PM_eddy_mean_W':samples['PM_eddy_W']['mean']},
        numerical_work_point_checks=checks,conditional_22kW_point_on_charged_shaft_screen=all(checks.values()),
        real_continuous_rating_pass=False,G4_pass=False)


def execute(tag,limit=5):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    p=read(PLAN);t=read(p['h22_target']['path'])
    check_sources(p['source_manifest'])
    runner=importlib.import_module(RUNNER.stem)
    cases=[]; gates={};target=None
    for job in p['jobs'][:limit]:
        role=job['group']
        sysr=live_resources();why,_=available_to_start(sysr,sysr,[])
        if why:
            write_new(H/(tag+'_resource_stop.json'),dict(stage=role,reason=why,retained_complete_cases=cases))
            raise SystemExit(why)
        assert footprint(H)['rounded_4KiB_bytes']+.25*GIB<=2*GIB and shutil.disk_usage('E:/').free>30*GIB
        rc,_=previous_attempt(job)
        assert rc in ('PENDING','COMPLETED')
        if rc=='PENDING':
            runner.run(PLAN,tag+'_'+role,[role],workers=1,max_new=1)
        a=read_case(job,t);cases.append(dict(stage=role,readback=a)); r=a['test_conditions']
        target=H/(tag+'_'+role+'_rated_readback.json')
        write_new(target,a)
        print('H22_ROTATING_POINT_READ',role,r['conservative_conditional_shaft_W'],
              r['required_minimum_DC_for_declared_fraction_V'],a['conditional_22kW_point_on_charged_shaft_screen'],flush=True)
        if not a['conditional_22kW_point_on_charged_shaft_screen']:
            gates[role+'_point']=False
            break
        gates[role+'_point']=True
        if role in ('h22_hot_m1_fine','h22_cold_m1_fine','h22_hot_m2_fine'):
            left=cases[1 if role=='h22_hot_m2_fine' else -2]['readback']['case']
            d=difference(left,a['case'])
            if role=='h22_hot_m2_fine':
                assert cases[1]['stage']=='h22_hot_m1_fine' and left['time_step_s']==a['case']['time_step_s']
            gates[role+'_mesh_or_timestep']=d['converged']
            write_new(H/(tag+'_'+role+'_paired_gate.json'),d)
            if not d['converged']:break
    full=len(cases)==5 and len(gates)==8 and all(gates.values())
    write_new(H/(tag+'_rating_stage_summary.json'),dict(utc=utc(),plan=source(PLAN),actual_completed_cases=cases,gates=gates,
        finite_electromagnetic_rating_pass=full,real_continuous_rating_pass=False,
        cold_hot_loss_maps_or_system_release=False,primary_blocker=None if full else 'Limited stages or at least one finite gate failed',
        G4_pass=False))
    guard()
    print('H22_ELECTROMAGNETIC_FINITE_STAGE_END',len(cases),full,target,flush=True)
    if not full and limit==5:
        raise SystemExit(1)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--prepare',action='store_true');ap.add_argument('--select',action='store_true')
    ap.add_argument('--run-tag');ap.add_argument('--max-stages',type=int,default=5)
    a=ap.parse_args()
    if a.prepare:prepare()
    if a.select:select()
    if a.run_tag:execute(a.run_tag,a.max_stages)
