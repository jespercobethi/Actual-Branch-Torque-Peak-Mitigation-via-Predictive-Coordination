"""Register the separate 22 kW route and start one finite zero-speed field screen."""
import argparse
import itertools
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import ROOT, G2, P2, guard, read, utc
from g4_native_queue_runner_v3 import WORK, check_sources, previous_attempt, run, source, write_new
from g4_audit_native_setup_readback_v3 import check_project

H=WORK/'h22_20261119_v1'
OMEGA=1160*math.pi/30
PAPER=Path('D:/论文下载/文献/2026.6.7-李奔-海上大型风机双驱电动变桨系统研究-最终修改.doc')
GEOMETRY=HERE/'g4_independent_candidate_protocol_v3.json'
RATED=P2/'G2_数值电磁模型最终验收证书_20261113.json'
ORIG=WORK/'evidence_v3/native_staggered_memory_recovery_view_20261119q.json'


def edit(old, new, pairs):
    text=old.read_text(encoding='utf-8-sig')
    for a,b in pairs:
        assert text.count(a)==1,(old,a,text.count(a))
        text=text.replace(a,b)
    compile(text,str(new),'exec')
    with new.open('x',encoding='utf-8',newline='\n') as f:f.write(text)
    return source(new)


def q_candidates():
    # Prospective search states, not design release. A four-corner dq
    # proposal using the hot baseline flux with its original local derivative.
    return [dict(id_A=d,iq_A=q,angle_deg=a) for (d,q),a in itertools.product(
        [(-40,110),(-52,108),(-55,117),(-35,128)],(0,5))]


def pre_size(points):
    import numpy as np
    from scipy.optimize import minimize_scalar
    old=read(RATED)
    assert old['G2_pass'] and old['G1_unchanged']
    prospective=[]
    task_pmin=22000/OMEGA
    for t in (20,120):
        row=next(r['rated'] for r in old['rotating_temperature_summaries'] if r['temperature_C']==t)
        rs=row['phase_R_atT_ohm']
        # Local anchor, not a saturation model; use only to choose solver inputs.
        Ld,Lq=(.00107949,.00280387) if t==20 else (.00125023,.00296027)
        lf0=row['mean_lambda_d_Wb'];lq0=row['mean_lambda_q_Wb'];Ls=lq0/80
        def preliminary_calc(d,q):
            fd=lf0+Ld*d;fq=lq0+Lq*(q-80)
            volts=math.hypot(rs*d-3*OMEGA*fq,rs*q+3*OMEGA*fd)
            return dict(temperature_C=t,Id_A=d,Iq_A=q,Ipeak_A=math.hypot(d,q),
                extrapolated_MovingTorque_Nm=4.5*(fd*q-fq*d),dq_terminal_peak_V=volts,
                copper_DC_W=1.5*rs*(d*d+q*q))
        # Same caps as the old prototype, evaluated with the original locally
        # anchored current-circle approximation; no global infeasibility proof.
        angle=np.linspace(0,math.pi/2,18001)
        d=-80*np.sin(angle);q=80*np.cos(angle)
        vmax=200/math.sqrt(3)
        ld=lf0+Ld*d;lq=Ls*q
        ok=np.hypot(rs*d-3*OMEGA*lq,rs*q+3*OMEGA*ld)<=vmax
        tt=4.5*(ld*q-lq*d)
        cap=float(max(tt[ok],default=0.))
        prospective.append(dict(T_C=t,baseline80A200V_proposal_only_torque_max_Nm=cap,
            proposed=[preliminary_calc(d,q) for d,q in dict.fromkeys((p['id_A'],p['iq_A']) for p in points)],
            report_axis_cold_hot_reference_flux_dq_Wb=[lf0,lq0]))
    return prospective,task_pmin


def prepare():
    guard()
    assert not H.exists()
    p=read(ORIG)
    check_sources(p['source_manifest']+p['independently_reused_sources'])
    point=q_candidates()
    assert all(math.hypot(v['id_A'],v['iq_A'])<=150 for v in point)
    s,h=pre_size(point)
    f=source(PAPER)
    assert f['sha256']=='ca76844d8bd09229555cdb8e619d8c342be0d4fb404bdb2a0b8272e02df88f8e'
    design=next(x for x in read(GEOMETRY)['motors'] if x['tilt_deg']==20)
    assert abs(design['derived']['Rs_phase_20C_ohm']-0.03338557993730408)<1e-12
    H.mkdir()
    policy=H/'h22_target_and_admission.json'
    write_new(policy,dict(schema='B_H22_DESIGN_TARGET_BEFORE_NEW_FE_V1',utc=utc(),paper=f,
        paper_table_2_2=dict(rated_output_kW=22,phase_count=3,rpm=1160,Nm_nominal=180,line_rms_V=135,t_declared_C=115),
        paper_RMxprt_table_3_3_output_W=21984,
        rated_output_W=22000,mechanical_rpm=1160,minimum_shaft_torque_Nm=h,application_class_Nm=180,
        if_torque_is_exactly_180_W=180*OMEGA,three_equal_motors_nominal_total_kW=66,
        base_prototype={'rated_case':source(RATED),'voltage_DC_V':200,'phase_peak_A':80,'rpm':200},
        high_power_variant={'nominal_DC_V':400,'minimum_DC_for_this_design_screen_V':380,
            'usable_modulation_fraction_of_Vdc_over_sqrt3':.92,'phase_peak_A_cap':150,
            'assumed_unmodelled_phase_end_leakage_H_max':.0003,
            'fixed_radial_geometry_V20_config_source':source(GEOMETRY),'geometry_design_id':design['config']['design_id'],
            'temperature_corners_for_numeric_check_C':[20,120], 'hardware_supply_or_rated_duty_confirmed':False},
        native_resource={'max_single_slot':1,'cores':1,'priv_GiB':2.5,'minimum_RAM_launch_GiB':3,
            'h22_branch_initial_charged_GiB':2.0,'E_minimum_GiB':30,'C_project_writes':False},
        raw_shaft_screen={'aux_core_loss_charged_against_moving_power':True,
            'mechanical_assumption_W':130,
            'mechanical_basis':'Thesis RMxprt assumed 130 W; imported here as a conditional screening allowance.',
            'subtract_rotating_PM_eddy_twice':False,'physical_shaft_dynamometer_validated':False},
        dqrating_screen=s,preliminary_dq_scope='Local extrapolation only to define DOE; actual Maxwell nonzero Id required.',
        static_native_prescribed_points=point,condition_voltage_and_current_caps_not_reused_for_G4=True,
        G4_pass=False, real_continuous_rating_pass=False))
    worker=HERE/'h22_static_worker_v1.py'
    watch=HERE/'h22_static_watchdog_v1.py'
    worker_ref=edit(HERE/'g4_chunk_worker_v2.py',worker,[
        ('from g4_sector_sampling import parameterize_zero,point_variations,extract',
         'from g4_sector_sampling import parameterize_zero,extract\nimport math\n\ndef point_variations(app,id_A,iq_A,angle):\n'
         '    assert math.hypot(id_A,iq_A)<=150 and id_A<=0 and iq_A>0\n'
         "    requested={'G4_Id':f'{id_A}A','G4_Iq':f'{iq_A}A','G4_Angle':f'{angle}deg'}\n"
         '    for key,value in requested.items():app[key]=value\n'
         '    return {key:[value] for key,value in requested.items()}'),
        ("folder=W34/'g4/native_chunks_v2'/label","folder=W34/'g4/h22_20261119_v1/static'/label"),
        ("out=W34/'g4/native_chunks_v2'/job['label']","out=W34/'g4/h22_20261119_v1/static'/job['label']")])
    watchdog_ref=edit(HERE/'g4_chunk_watchdog_mem_v3.py',watch,[
        ("control=W34/'g4/chunk_control_v2'/label","control=W34/'g4/h22_20261119_v1/control_static'/label"),
        ("worker=HERE/'g4_chunk_worker_v2.py'","worker=HERE/'h22_static_worker_v1.py'"),
        ("progress=W34/'g4/native_chunks_v2'/label","progress=W34/'g4/h22_20261119_v1/static'/label"),
        ("result=W34/'g4/native_chunks_v2'/label","result=W34/'g4/h22_20261119_v1/static'/label")])
    label='h22_v20_hot_current_screen_20261119a'
    pf=H/'job_h22_hot_static_20261119a.json'
    write_new(pf,dict(label=label,tilt_deg=20,temperature_C=120,steel_mm=5,gap_mm=.5,points=point,
                      purpose='H22only_candidate_screen',native_cores=1,h22_registration=source(policy)))
    job=dict(label=label,kind='static',group='h22_hot_static_probe',tilt_deg=20,temperature_C=120,mesh_level=1,
             points=len(point),params=source(pf),watchdog=watchdog_ref,
             native_result=str(H/'static'/label/'worker_result.json'),
             watchdog_result=str(H/'control_static'/label/'watchdog_result.json'))
    view=H/'h22_hot_static_view_20261119a.json'
    needed=[source(p) for p in (ROOT/'config/active_G2_design_current.json',HERE/'g4_sector_motion_builder.py',
        HERE/'g4_sector_sampling.py',HERE/'g4_sector_sampling_singlecore_v1.py',HERE/'g4_memory_monitor_v1.py',
        policy,Path(__file__),ORIG)]
    write_new(view,dict(schema='B_G4_NATIVE_RESUMABLE_QUEUE_V3',utc=utc(),
          independent_h22_workstream_only=True,groups={job['group']:1},jobs=[job],
          source_manifest=p['source_manifest']+needed+[worker_ref,watchdog_ref],independently_reused_sources=[],
          h22_target=source(policy),G4_pass=False, real_continuous_rating_pass=False))
    guard()
    print('H22_STATIC_CANDIDATE_VIEW_FROZEN',view,flush=True)


def launch(tag):
    v=H/'h22_hot_static_view_20261119a.json'
    m=read(v);j=m['jobs'][0]
    run(v,tag,[j['group']],workers=1,max_new=1)
    r, refs=previous_attempt(j)
    assert r=='COMPLETED'
    setup=check_project(j)
    out=H/'h22_hot_static_saved_setup_20261119a.json'
    write_new(out,dict(view=source(v),watchdog=refs,readback=setup))
    print('H22_STATIC_PROJECT_READ_BACK',out,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--prepare',action='store_true')
    p.add_argument('--start-tag')
    a=p.parse_args()
    if a.prepare:prepare()
    if a.start_tag:launch(a.start_tag)
