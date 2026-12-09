"""Actual80A binding, fixed physics, steady-period and timestep/mesh validation."""
from pathlib import Path
import os,json,time,math,shutil,hashlib,traceback,csv
import numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
from verified_em_post import extract_point
ROOT=Path(__file__).resolve().parents[1]
pre=json.loads((ROOT/'em/excitation_preflight_receipt.json').read_text(encoding='utf-8'));assert pre['status']=='PASS_ACTUAL_THREE_PHASE_CURRENT_AND_GEOMETRIC_RESISTANCE_PREFLIGHT'
old=json.loads((ROOT/'em/transient_loss_receipt_v5.json').read_text(encoding='utf-8'));dq=json.loads((ROOT/'em/dq_map_receipt.json').read_text(encoding='utf-8'))
source=Path('E:/B_remaining_optimization_20261109_v4/em/excitation_binding_preflight/B4_rotating_loss.aedt');folder=source.parent.parent/'transient_v7_BE_refinement';folder.mkdir(exist_ok=False);project=folder/source.name;shutil.copy2(source,project)
plan=dict(old['plan']);angle=math.atan2(dq['axes']['q'][1],dq['axes']['q'][0]);points=[dict(name='B7_Q80_dt0250',current=80.,dt=.00025,steel=3.,gap=.33,band_segments=600,stop_s=.2),dict(name='B7_Q80_dt0125',current=80.,dt=.000125,steel=3.,gap=.33,band_segments=600,stop_s=.2),dict(name='B7_Q80_dt0125_MeshFine',current=80.,dt=.000125,steel=2.,gap=.2,band_segments=1200,stop_s=.2)]
plan.update(points=points,excitation_q_angle_rad=angle,dispatch='single_core_asynchronous_verified_current_BE_refinement_after_RK_fallback_identified',cores=1,per_invocation_solver_budget_s=14400, time_integration='BackwardEuler', prior_BE_dt1ms_to_half_ms_PM_change=0.1195575520049217,prior_time_loss_gate_failed_retained=True,RK_with_windings_rejected_by_vendor=True,direct_current_diagnostic_strict_equivalence_failed=True,
    steady_rule='Start with2electrical periods. Compare the final two60mechanical-degree half-periods of global torque/rotating-dq flux and total losses; all must repeat within1%. Otherwise extend to3periods and recheck. This is fixed before the first real80A full-period results.',
    analysis_window='Final complete0.1s electrical period AFTER the stated periodicity check; original torque2%,loss5%,resistance5%targets unchanged',
    physical_half_period_symmetry='36slots,6alternating identical poles and balanced currents imply global torque/loss and rotating-dq flux repeat after60mechanical degrees (0.05s at200rpm)',
    direct_winding_current_binding=True,external_winding_resistance_ohm=0,external_end_inductance_H=0,
    original_3period_runtime_failures_preserved=True,source_project_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
    actual_current_max_error_target_A=1e-5,full_G2_real_acceptance=False)
(ROOT/'config/verified_loaded_protocol_v7.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
no=next(p for p in old['points'] if p['name']=='B4_NoLoad');assert no['current']==0 and no['mean_iq_A']==0
r=dict(status='RUNNING',project=str(project),plan=plan,points=[no],reused_no_load_source_sha256=hashlib.sha256((ROOT/'em/B4_NoLoad_serial_waveforms.csv').read_bytes()).hexdigest(),
    rejected_invalid_prior_load_cases=['B4_Q80_TimeCoarse','B4_Q80_TimeFine'],invalid_case_reason='Actual winding currents0A; no acceptance or thermal source from these labels',full_G2_physical_acceptance=False)
app=None;start=time.time();stage='open'
def progress(s,**extra):
    global stage
    stage=s;v=dict(stage=s,completed_real_load_points=len(r['points'])-1,elapsed_s=time.time()-start,**extra);(ROOT/'evidence/verified_refinement_progress.json').write_text(json.dumps(v),encoding='utf-8');print(json.dumps(v),flush=True)
def bind():
    check={}
    for ph,shift in zip('ABC',['','-120deg','+120deg']):
        b=next(b for b in app.boundaries if b.name=='Phase'+ph);expr=f'B4_Ipk*cos(2*pi*B4_fe*time+B4_thetaq{shift})'
        b.props['Type']='Current';b.props['IsSolid']=False;b.props['Current']=expr;b.props['Resistance']='0ohm';b.props['Inductance']='0H';assert b.update();assert str(b.props['Current'])==expr
        check[b.name]=dict(Current=str(b.props['Current']),Resistance=str(b.props['Resistance']),IsSolid=bool(b.props['IsSolid']))
    return check
def solve(name):
    begin=time.time();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        if time.time()-begin>14400:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared4hour per-invocation budget')
        progress(name,solve_elapsed_s=time.time()-begin);time.sleep(10)
    return time.time()-begin
def steady_check(point):
    rows=list(csv.DictReader((ROOT/f"em/{point['name']}_verified_waveforms.csv").open(encoding='utf-8')));t=np.array([float(v['time_s']) for v in rows]);end=point['stop_s'];a=(t>=end-.1-1e-9)&(t<=end-.05+1e-9);b=t>=end-.05-1e-9;result={}
    reference=abs(dq['points'][next(i for i,p in enumerate(dq['points']) if p['id_A']==0 and p['iq_A']==80)]['torque_Nm'])
    for key in ['Moving1.Torque','CoreLoss','SolidLoss','StrandedLoss','verified_lambda_d_Wb','verified_lambda_q_Wb']:
        assert key in rows[0],key;v=np.array([float(row[key]) for row in rows]);va=v[a];vb=v[b]
        ma=np.trapezoid(va,t[a])/(t[a][-1]-t[a][0]);mb=np.trapezoid(vb,t[b])/(t[b][-1]-t[b][0])
        floor=reference if key=='Moving1.Torque' else 1e-4
        result[key+'_mean_relative']=float(abs(ma-mb)/max(abs(ma),abs(mb),floor))
        if key.startswith('verified_lambda') or key=='Moving1.Torque':
            ref=np.interp(t[b]-.05,t[a],va);den=max(float(np.sqrt(np.mean(vb**2))),reference if key=='Moving1.Torque' else .001)
            result[key+'_wave_RMS_relative']=float(np.sqrt(np.mean((ref-vb)**2))/den)
    return dict(metrics=result,passed=all(value<=.01 for value in result.values()))
try:
    app=Maxwell2d(project=str(project),design='H36P6',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
    pm=[n for n in app.modeler.object_names if n.startswith('PM')];r['actual_PM_body_frames']={n:app.modeler[n].part_coordinate_system for n in pm};assert len(pm)==12 and all(v.startswith('B4_CS_PM') for v in r['actual_PM_body_frames'].values())
    r['reopened_object_count']=len(app.modeler.object_names);mesh={m.name:m for m in app.mesh.meshoperations};app['B4_fe']='10Hz';app['B4_thetaq']=f'{angle:.16g}rad'
    for point in points:
        progress(point['name']);app['B4_BandN']=str(point['band_segments']);app['B4_Ipk']='80A'
        mesh['MotorLength'].props['MaxLength']=f"{point['steel']}mm";mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f"{point['gap']}mm";mesh['AirgapLength'].update();r['last_actual_bindings']=bind()
        setup=app.create_setup(point['name']);setup.props['TimeIntegrationMethod']='BackwardEuler';setup.props['StopTime']='0.2s';setup.props['TimeStep']=f"{point['dt']}s";setup.props['SaveFieldsType']='None';setup.props['OutputPerObjectCoreLoss']=True;setup.props['OutputPerObjectSolidLoss']=True;setup.props['OutputError']=True;assert setup.update();assert app.validate_simple()==1;app.save_project()
        elapsed=solve(point['name']);row=extract_point(app,point,ROOT,plan,dq['axes']['d']);check=steady_check(point)
        if not check['passed']:
            progress(point['name']+'_extend_to_third_period');point['stop_s']=.3;setup.props['StopTime']='0.3s';assert setup.update();app.save_project();elapsed+=solve(point['name']);row=extract_point(app,point,ROOT,plan,dq['axes']['d']);check=steady_check(point)
        row.update(periodicity_check=check,actual_winding_bindings=r['last_actual_bindings'],solver_elapsed_s=elapsed,verified_actual_load=True)
        r['points'].append(row);(ROOT/'em/verified_refinement_partial_v7.json').write_text(json.dumps(r,indent=2),encoding='utf-8');assert check['passed'],'Periodic state not verified; do not start a later acceptance point'
        assert row['active_copper_resistance_relative_difference']<=.05 and abs(row['mean_iq_A']-80)<.001 and abs(row['mean_id_A'])<.001
    data={p['name']:p for p in r['points']};a=data['B7_Q80_dt0250'];b=data['B7_Q80_dt0125'];f=data['B7_Q80_dt0125_MeshFine']
    r['time_torque_relative_change']=abs(a['last_cycle_average_torque_Nm']-b['last_cycle_average_torque_Nm'])/abs(b['last_cycle_average_torque_Nm']);r['mesh_torque_relative_change']=abs(b['last_cycle_average_torque_Nm']-f['last_cycle_average_torque_Nm'])/abs(f['last_cycle_average_torque_Nm'])
    r['loss_relative_changes']={field:dict(time=abs(a[field]-b[field])/max(abs(b[field]),1e-9),mesh=abs(b[field]-f[field])/max(abs(f[field]),1e-9)) for field in ['CoreLoss_last_cycle_W','SolidLoss_last_cycle_W','StrandedLoss_last_cycle_W']}
    r['status']='VERIFIED_CURRENT_CONDITIONAL_ROTATING_FIELD_STUDY_COMPLETE'
except Exception as e:r.update(status='FAILED_OR_PARTIAL',stage=stage,error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception as e:r['save_error']=str(e)
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    r['elapsed_s']=time.time()-start;(ROOT/'em/verified_refinement_receipt_v7.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k in ['status','stage','error','time_torque_relative_change','mesh_torque_relative_change']},ensure_ascii=True))
if r['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
