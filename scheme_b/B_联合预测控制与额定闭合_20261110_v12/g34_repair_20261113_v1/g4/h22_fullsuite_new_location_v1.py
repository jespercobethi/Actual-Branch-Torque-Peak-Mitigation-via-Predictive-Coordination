"""Run the H22 native and thermal prerequisite chain in a fresh model directory."""
import argparse
import importlib
import json
import math
from pathlib import Path
import re
import shutil
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import BASE, D34, ROOT, R34, W34, guard, read, utc
from g4_native_queue_runner_v3 import (CONTROL, GIB, available_to_start, check_sources, live_resources,
    previous_attempt, source, write_new)
from g4_native_storage_plan_v3 import footprint
from h22_initial_protocol_v1 import H, edit
from h22_rated_acceptance_v2 import check_saved_decimal
from h22_cold_voltage_recovery_v1 import FAILED, HOT, HOT_FINE, HOT_TIME, verify_artifacts
from h22_cold_q94_resume_after_license_v1 import REG
from g4_collect_native_queue_v3 import difference
from h22_hot_point_thermal_transient_v1 import MODELS, run_decay, solve_all
import h22_rotational_rating_stage_v1 as rot

NEW=W34/'g4/h22_fullsuite_20261119ag'
PLAN=NEW/'h22_fullsuite_native_manifest.json'
TASKS=D34/'g4_experiment_protocol_root_v2.json'
LAYOUT=BASE/'机械齿形与装配设计_20261119_v1/gear_design_numeric.json'
STACK_PROOF=W34/'_temp/h22_license_fullsuite_20261119af/receipt.json'
AUTH=NEW/'S_release'/'h22_qualified_plant_and_run_binding.json'
HOT_PHASES=('hot_m1_coarse','hot_m1_fine')
SETUP_BASIS=H/'h22_rotation_current102_view_20261119h.json'


def model_stage_info(assignment):
    r=assignment['case']; c=assignment['test_conditions']
    return dict(temperature_C=r['temperature_C'],rpm=r['rpm'],current_dq_A=[r['id_A'],r['iq_A']],
        shaft_W=c['conservative_conditional_shaft_W'],shaft_Nm=c['conservative_conditional_shaft_Nm'],
        required_DC_V=c['required_minimum_DC_for_declared_fraction_V'],
        gate=assignment['conditional_22kW_point_on_charged_shaft_screen'])


def shared_placement():
    k=read(LAYOUT)
    assert k['geometric_pre_design_pass'] and not k['iso6336_fatigue_pass']
    a=k['assembly']; b=k['mechanical_screen']
    assert a['installation_azimuth_deg_clockwise_from_top']==[0,120,240] and b['total_ratio']==600
    pos=a['gear_pitch_centres_xy_mm']
    assert len(pos)==3 and pos[0][1]>0 and pos[1][0]>0 and pos[2][0]<0
    assert all(abs(math.hypot(*p)-1248)<1e-8 for p in pos)
    return dict(datum='Blade root along pitch axis; x right, y up; one rotor electrical frame per motor.',
                pinion_xy_mm=pos,angle_clockwise_deg=[0,120,240],
                drive_order=['top','lower_right','lower_left'],
                placement_used_as_electrical_phase_offset=False,
                layout_parent=source(LAYOUT))


def prepare():
    guard()
    assert not NEW.exists()
    assert read(STACK_PROOF)['daemon_active']
    main=read(SETUP_BASIS);cold=read(REG)
    check_sources(main['source_manifest']+cold['source_manifest'])
    assert main['h22_target']==cold['h22_target']
    for p in (HOT,HOT_FINE):
        a=read(p);verify_artifacts(a)
        assert (a['case']['rpm'],a['case']['temperature_C'],a['case']['id_A'],a['case']['iq_A'])==(1160,120,-52,102)
        assert a['conditional_22kW_point_on_charged_shaft_screen']
    assert read(HOT_TIME)['converged']
    assert not read(FAILED)['conditional_22kW_point_on_charged_shaft_screen']
    p=read(main['h22_target']['path'])
    c=p['high_power_variant']
    assert (p['rated_output_W'],p['mechanical_rpm'],c['minimum_DC_for_this_design_screen_V'])==(22000,1160,380)
    assert (c['nominal_DC_V'],c['phase_peak_A_cap'])==(400,150)
    placement=shared_placement()
    protocol=read(TASKS)
    assert protocol['validation']['tasks']==80 and protocol['stress']['tasks']==16
    NEW.mkdir()
    for folder in ('model_jobs','electromagnetic','thermal','S_release','logs'):
        (NEW/folder).mkdir()
    worker=HERE/'h22_fullsuite_new_location_worker_v1.py';wdg=HERE/'h22_fullsuite_new_location_watchdog_v1.py'
    root="g4/h22_fullsuite_20261119ag/"
    pworker=edit(rot.WORKER,worker,[
        ("folder=W34/'g4/h22_20261119_v1/rotating'/label",f"folder=W34/'{root}models'/label"),
        ("folder=W34/'g4/h22_20261119_v1/rotating'/job['label']",f"folder=W34/'{root}models'/job['label']")])
    pwdg=edit(rot.WATCHDOG,wdg,[
        ("control=W34/'g4/h22_20261119_v1/control_rotating'/label",f"control=W34/'{root}control'/label"),
        ("worker=HERE/'h22_rotating_worker_v1.py'","worker=HERE/'h22_fullsuite_new_location_worker_v1.py'"),
        ("progress=W34/'g4/h22_20261119_v1/rotating'/label",f"progress=W34/'{root}models'/label"),
        ("result=W34/'g4/h22_20261119_v1/rotating'/label",f"result=W34/'{root}models'/label")])
    d={k['group']:k for k in cold['jobs']}
    current_job=next(j for j in main['jobs'] if j['group']=='h22_hot_m2_fine')
    specs=[
        ('T20_q94_M1_coarse',d['h22_cold94_coarse'],20,94,1,800),
        ('T20_q94_M1_fine',d['h22_cold94_fine'],20,94,1,1600),
        ('T20_q94_M2_fine',current_job,20,94,2,1600),
        ('T120_q102_M2_fine',current_job,120,102,2,1600),
        ('T80_q98p8_M1_holdout',d['h22_cold94_fine'],80,98.8,1,1600)]
    rows=[]
    for label,template,T,iq,mesh,n in specs:
        label='h22a_'+label
        ref=read(template['params']['path'])
        assert ref['dt_s']==rot.STOP/n and ref['native_cores']==1 and ref['tilt_deg']==20
        assert (ref['steel_mm'],ref['gap_mm'])==((5,.5) if mesh==1 else (3,.33))
        physical=dict(ref,label=label,temperature_C=T,points=[dict(id_A=-52,iq_A=iq,rpm=1160)],
                      purpose='H22_fullsuite_independent_new_model_location')
        f=NEW/'model_jobs'/(label+'.json')
        write_new(f,physical)
        rows.append(dict(template,label=label,group=label,params=source(f),temperature_C=T,mesh_level=mesh,
                watchdog=pwdg,native_result=str(NEW/'models'/label/'worker_result.json'),
                watchdog_result=str(NEW/'control'/label/'watchdog_result.json')))
    notes=[source(p0) for p0 in (Path(__file__),HERE/'h22_hot_point_thermal_transient_v1.py',
          HERE/'h22_thermal_rating_check_v3.py',HOT,HOT_FINE,HOT_TIME,SETUP_BASIS,REG,LAYOUT,STACK_PROOF,TASKS)]
    write_new(PLAN,dict(schema='B_G4_NATIVE_RESUMABLE_QUEUE_V3',utc=utc(),source_manifest=
        cold['source_manifest']+main['source_manifest']+notes+[pworker,pwdg],
        independently_reused_sources=[],jobs=rows,groups={r['group']:1 for r in rows},
        new_model_root=str(NEW/'models'),planned_storage_GiB=2.,native_cores=1,
        h22_target=main['h22_target'],actual_geometric_placement=placement,
        completed_hot_witnesses=[source(HOT),source(HOT_FINE),source(HOT_TIME)],
        settings_contract=dict(phase_current_cap_A=150,nominal_Vdc=400,min_Vdc=380,
            speed_rpm=1160,use_existing_0p30mH_reserve=True,power_min_W=22000),
        T80_coordinate_is_a_holdout_declared_before_any_new_cold_result=True,
        joint_suites=dict(S004_S011='development first',observed_s_regression=16,formal_new_S=16,formal_new_V=80,
            actor_information_contract=['raw14','reference2','received_capacity3'],
            stage_gate_file=str(AUTH),prior_old_motor_or_gears_not_qualified_as_H22_truth=True),
        real_continuous_rating_pass=False,G4_pass=False))
    print('H22_FULLSUITE_NEW_PATH_PREPARED',PLAN,flush=True)
    guard()


def progress(status,entries,**extras):
    current=NEW/'logs/live.json'
    tmp=current.with_suffix('.pending')
    tmp.write_text(json.dumps(dict(utc=utc(),status=status,native_results=entries,G4_pass=False,**extras),
                              ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    tmp.replace(current)


def thermal(stage_records):
    all_records=list(stage_records.values())
    heat=(1.05*max(x['case']['samples']['stator_core_W']['maximum'] for x in all_records),
          1.05*max(sum(x['case']['samples'][k]['maximum'] for k in ('rotor_core_W','PM_eddy_W')) for x in all_records),130.)
    ip=max(math.hypot(x['case']['id_A'],x['case']['iq_A']) for x in all_records)
    assessed=solve_all(ip,heat)
    g=next(m for m in MODELS if m['name']=='jacket_with_potted_endcaps_B')
    matches=[]
    for node in (1,2):
        lo=run_decay(g,ip,heat,.0006,2.,14400,node)
        hi=run_decay(g,ip,heat,.0003,1.,14400,node)
        peak=lambda v:max(v['cold_start_and_uniform_100C_start_peak_C'])
        assert abs(peak(hi)-peak(lo))<1.
        matches.append(dict(heat_deposited_in_rotor=(node==1),coarse=lo,fine=hi))
    th=max(peak(a['fine']) for a in matches)
    h=NEW/'thermal/h22_seven_sampled_witnesses_conditioned_heat.json'
    write_new(h,dict(utc=utc(),peak_cold_and_hot_start_C=th,assumed_115C_gate=bool(th<=115),
        sources=[source(PLAN),source(HOT),source(HOT_FINE)],sampled_rotating_points=len(all_records),heat_sources_W=heat,
        dc_rms_bound_from_higher_phase_current_node_A=ip,condition_models=assessed,heat_histories=matches,
        rotation_thermal_scope='finite rated-point sources with conservative per-sample padding and named cooling',
        real_continuous_rating_pass=False,G4_pass=False))
    print('H22_NEW_FULLSUITE_CONDITIONAL_THERMAL',h,th,flush=True)
    return h,th<=115


def run(tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    p=read(PLAN);check_sources(p['source_manifest'])
    assert len(p['jobs'])==5
    t=read(p['h22_target']['path'])
    runner=importlib.import_module(rot.RUNNER.stem)
    rot.check_saved=check_saved_decimal
    records={k:read(f) for k,f in zip(HOT_PHASES,(HOT,HOT_FINE),strict=True)}
    entries=[]
    pairs=[]
    for job in p['jobs']:
        role=job['group']
        progress('RUNNING_NATIVE',entries,current=role,expected_maxwell_path=job['native_result'])
        try:
            checkpoint=NEW/'electromagnetic'/(role+'_rated_readback.json')
            if checkpoint.is_file():
                v=read(checkpoint);verify_artifacts(v)
            else:
                res=live_resources();reason,_=available_to_start(res,res,[])
                if reason:raise RuntimeError(reason)
                import psutil
                if not any((i.info.get('name') or '').lower()=='ansyslmd.exe' for i in psutil.process_iter(['name'])):
                    raise RuntimeError('Ansys active vendor daemon no longer available')
                assert footprint(NEW)['rounded_4KiB_bytes']+.25*GIB<=2*GIB
                assert shutil.disk_usage('E:/').free>=30*GIB
                st,_=previous_attempt(job)
                assert st in ('PENDING','COMPLETED')
                if st=='PENDING':
                    runner.run(PLAN,tag+'_'+role,[role],workers=1,max_new=1)
                v=rot.read_case(job,t)
                verify_artifacts(v)
                write_new(checkpoint,v)
            assert Path(v['case']['native_project']['path']).resolve().is_relative_to((NEW/'models').resolve())
            entries.append(dict(role=role,result=source(checkpoint),measured=model_stage_info(v)))
            records[role]=v
            print('H22_FULLSUITE_MODEL_POINT',role,model_stage_info(v),flush=True)
            if not v['conditional_22kW_point_on_charged_shaft_screen']:
                raise RuntimeError('Unchanged native power, field or supply gate not passed.')
            reference={'h22a_T20_q94_M1_fine':'h22a_T20_q94_M1_coarse',
                       'h22a_T20_q94_M2_fine':'h22a_T20_q94_M1_fine',
                       'h22a_T120_q102_M2_fine':'hot_m1_fine'}.get(role)
            if reference:
                fp=NEW/'electromagnetic'/(role+'_refinement.json')
                comparison=difference(records[reference]['case'],v['case'])
                if fp.exists():
                    assert read(fp)==comparison
                else:
                    write_new(fp,comparison)
                pairs.append(source(fp))
                if not comparison['converged']:raise RuntimeError('Time/mesh aggregate gate not passed.')
        except (SystemExit,Exception) as error:
            progress('STOPPED_TEST_RETAINED',entries,blocked_at=role,error=str(error))
            raise
    progress('RUNNING_THERMAL',entries)
    thermal_path,heat=thermal(records)
    qualified=NEW/'electromagnetic/h22_native_and_thermal_summary.json'
    write_new(qualified,dict(utc=utc(),inputs=source(PLAN),native_result=entries,refinements=pairs,
         retained_previous_120C_readback=[source(HOT),source(HOT_FINE)],thermal=source(thermal_path),
         conditional_electromagnetic_five_new_native_points_pass=True,conditional_thermal_pass=bool(heat),
         no_wide_current_state_field_model_released_for_closed_loop=True,
         real_continuous_rating_pass=False,G4_pass=False))
    # A rated-point check cannot provide motor flux/torque at arbitrary states of S.
    if not heat:
        progress('STOPPED_CONDITIONAL_COOLING_GATE',entries,summary=source(qualified))
        raise SystemExit(1)
    progress('H22_NATIVE_THERMAL_PASS_AWAITING_WIDE_DOMAIN_S_MODEL',entries,
        conditional_rating=source(qualified),S_trajectories_generated=0,
        S_release_blocking_items=['H22 verified signed dq/speed/temperature maps for the full task bounds',
                                  'H22 closed-loop actor nominal cache bound to the new assembly and drive',
                                  'finite contact dynamics in new branch mapping checked before S release'])
    guard()
    print('H22_FULLSUITE_NATIVE_AND_CONDITIONAL_HEAT_END; FORMAL_S_REQUIRES_WIDE_MODEL',qualified,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--prepare',action='store_true');p.add_argument('--run-tag')
    a=p.parse_args()
    if a.prepare:prepare()
    if a.run_tag:run(a.run_tag)
