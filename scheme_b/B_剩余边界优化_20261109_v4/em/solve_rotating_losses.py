"""Conditional rotating Maxwell model, timestep/spatial checks, explicit losses."""
from pathlib import Path
import os,json,math,shutil,time,traceback,csv,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1];PREV=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
dq=json.loads((ROOT/'em/dq_map_receipt.json').read_text(encoding='utf-8'))
assert dq['status']=='CONDITIONAL_NONLINEAR_DQ_MAP_AND_LOCAL_INCREMENTAL_MATRIX_SOLVED'
source=Path(dq['project']);work=Path('E:/B_remaining_optimization_20261109_v4/em/transient_losses_v4');work.mkdir(parents=True,exist_ok=False)
project=work/'B4_rotating_loss.aedt';shutil.copy2(source,project)
lib=json.loads((PREV/'em/material_library_receipt.json').read_text(encoding='utf-8'))
geom=json.loads((PREV/'em/nonlinear_conditional_export.json').read_text(encoding='utf-8'))
Rtotal=geom['Rs_phase_20C_ohm'];Ractive=Rtotal*(.36/(.36+.35));Rend=Rtotal-Ractive
points=[dict(name='B4_NoLoad',current=0.,dt=.001,steel=3.,gap=.33,band_segments=600),dict(name='B4_Q80_TimeCoarse',current=80.,dt=.001,steel=3.,gap=.33,band_segments=600),
    dict(name='B4_Q80_TimeFine',current=80.,dt=.0005,steel=3.,gap=.33,band_segments=600),dict(name='B4_Q80_MeshFine',current=80.,dt=.0005,steel=2.,gap=.2,band_segments=1200)]
plan=dict(status='DECLARED_BEFORE_TRANSIENT_SOLVES',rpm=200,electrical_Hz=10,pole_pairs=3,stop_s=.3,last_cycle_start_s=.2,points=points,
    copper_bulk_conductivity_S_m=58e6,slot_fill_assumed=.4,effective_stranded_conductivity_S_m=.4*58e6,
    PM_conductivity_assumed_S_m=555555.5556,PM_conductivity_scope='Generic numerical hypothesis from a different-grade official PyAEDT example; not material identification',
    steel_loss_coefficients_source=lib['source_sha256'],kh=lib['core_loss_coefficients_library_raw']['kh'],kc=lib['core_loss_coefficients_library_raw']['kc'],ke=lib['core_loss_coefficients_library_raw']['ke'],
    core_loss_equivalent_manufacturing_cut_depth='0mm',physical_lamination_thickness_verified=False,phase_R20_total_ohm=Rtotal,phase_R20_active_ohm=Ractive,phase_R20_end_ohm=Rend,
    source_urls=['https://examples.aedt.docs.pyansys.com/version/dev/examples/low_frequency/motor/aedt_motor/pm_synchronous.html','https://aedt.docs.pyansys.com/version/stable/API/_autosummary/ansys.aedt.core.maxwell.Maxwell2d.assign_rotate_motion.html'],
    time_and_mesh_torque_relative_target=.02,loss_relative_target=.05,resistance_relative_target=.05,physical_rating_claim=False)
plan['numerical_resource_revision']='After retained1800segment full-model probe, refine600->1200motion interfaces and3mm/.33mm->2mm/.2mm spatial meshes. Physical materials/geometry/current/speed and convergence targets unchanged.'
(ROOT/'config/transient_loss_protocol_v4.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
r=dict(status='RUNNING',project=str(project),plan=plan,points=[],full_G2_physical_acceptance=False);app=None;start=time.time();stage='open'
def progress(s):
    global stage
    stage=s;(ROOT/'evidence/transient_progress.json').write_text(json.dumps(dict(stage=s,completed=len(r['points']),elapsed_s=time.time()-start)),encoding='utf-8');print(s,flush=True)
def extract(setup,expressions):
    data=app.post.get_solution_data(expressions=expressions,setup_sweep_name=setup+' : Transient',report_category='Transient')
    assert data;series={};times=None
    for expression in expressions:
        x,y=data.get_expression_data(expression,convert_to_SI=True);x=np.ravel(x);y=np.ravel(y)
        if times is None:times=x
        else:assert len(times)==len(x) and np.max(abs(times-x))<1e-10
        series[expression]=y
    return times,series
try:
    progress('converting_copy_to_transient');app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    app.solution_type='TransientXY'
    for setup in list(app.setup_names):app.delete_setup(setup)
    coilnames=[n for n in app.modeler.object_names if n.startswith('Coil')];pmnames=[n for n in app.modeler.object_names if n.startswith('PM')];assert len(coilnames)==72 and len(pmnames)==12
    copper=app.materials.add_material('B4_HYP_stranded_fill40_effective');copper.conductivity=.4*58e6;copper.permeability=1;copper.mass_density=.4*8960;assert app.assign_material(coilnames,copper.name)
    # Face-attached material axes make PM coercivity rotate with its body.
    # At t=0 each axis is independently checked against the original global vector.
    import sys
    sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
    gc=json.loads((PREV/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'));gdata=build_geometry(gc)
    directions={p['name']:np.asarray(p['magnetization_direction'],dtype=float) for p in gdata['magnets']};r['PM_material_frames']=[]
    for name in pmnames:
        pm=app.modeler[name];material=app.materials[pm.material_name];material.conductivity=plan['PM_conductivity_assumed_S_m']
        center=np.asarray(pm.faces[0].center,dtype=float);desired=directions[name];desired=desired/np.linalg.norm(desired)
        edges=sorted(pm.edges,key=lambda e:e.length,reverse=True)[:2]
        edge=max(edges,key=lambda e:float((np.asarray(e.midpoint)-center)@desired))
        axis=np.asarray(edge.midpoint)-center;axis=axis/np.linalg.norm(axis);assert float(axis@desired)>.99999
        cs=app.modeler.create_face_coordinate_system(face=pm.faces[0],origin=pm.faces[0],axis_position=edge,axis='X',name='B4_CS_'+name);assert cs
        pm.part_coordinate_system=cs.name;material.magnetic_coercivity=[-1.22/(4e-7*math.pi*1.05),1,0,0]
        r['PM_material_frames'].append(dict(object=name,coordinate_system=cs.name,initial_global_axis=axis.tolist(),dot_original=float(axis@desired)))
    app.modeler.set_working_coordinate_system('Global')
    steel=app.materials['DW465_50_installed_library'];loss=lib['core_loss_coefficients_library_raw']
    steel.set_electrical_steel_coreloss(kh=loss['kh'],kc=loss['kc'],ke=loss['ke'],kdc=0,cut_depth='0mm')
    assert app.set_core_losses(['Stator','RotorSteel'],core_loss_on_field=False);assert app.eddy_effects_on(pmnames,True)
    app['B4_BandN']='600'
    band=app.modeler.create_circle([0,0,0],104.5,num_sides='B4_BandN',name='B4_MotionBand',material='vacuum');assert band
    assert app.modeler.subtract('Airgap',band,keep_originals=True)
    assert app.modeler.subtract('OuterAir',band,keep_originals=True)
    motion=app.assign_rotate_motion(band.name,coordinate_system='Global',axis='Z',start_position='0deg',has_rotation_limits=False,angular_velocity='200rpm');assert motion;r['motion_boundary']=motion.name
    eq=np.asarray(dq['axes']['q']);angle=math.atan2(eq[1],eq[0]);app['B4_Ipk']='0A';app['B4_fe']='10Hz';app['B4_thetaq']=f'{angle:.16g}rad'
    for ph,shift in zip('ABC',['','-120deg','+120deg']):app['I_'+ph]=f'B4_Ipk*cos(2*pi*B4_fe*time+B4_thetaq{shift})'
    mesh={m.name:m for m in app.mesh.meshoperations};assert 'MotorLength' in mesh and 'AirgapLength' in mesh
    app.save_project();r['validation_codes']={}
    for point in points:
        progress(point['name']);app['B4_Ipk']=f"{point['current']}A"
        app['B4_BandN']=str(point['band_segments'])
        mesh['MotorLength'].props['MaxLength']=f"{point['steel']}mm";mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f"{point['gap']}mm";mesh['AirgapLength'].update()
        setup=app.create_setup(point['name']);setup.props['StopTime']='0.3s';setup.props['TimeStep']=f"{point['dt']}s";setup.props['SaveFieldsType']='None';setup.props['OutputPerObjectCoreLoss']=True;setup.props['OutputPerObjectSolidLoss']=True;setup.props['OutputError']=True;assert setup.update()
        r['validation_codes'][point['name']]=app.validate_simple();app.save_project();assert app.analyze_setup(point['name'],cores=2)
        categories=app.post.available_quantities_categories(report_category='Transient',solution=point['name']+' : Transient')
        quantity_groups={category:app.post.available_report_quantities(report_category='Transient',solution=point['name']+' : Transient',quantities_category=category) for category in categories}
        quantities=sorted(set(q for values in quantity_groups.values() for q in values));r['available_quantities']=quantity_groups
        torque=motion.name+'.Torque'
        if torque not in quantities:torque=next((q for q in quantities if q.endswith('.Torque')),'RotorTorque.Torque')
        standard=['CoreLoss','SolidLoss','StrandedLoss','FluxLinkage(PhaseA)','InducedVoltage(PhaseA)']+[f'{kind}(Phase{ph})' for kind in ['InputVoltage','InputCurrent'] for ph in 'ABC']
        object_losses=[q for q in quantities if any(kind in q for kind in ['CoreLoss','SolidLoss','StrandedLoss']) and any(obj in q for obj in ['Stator','RotorSteel',*pmnames])]
        wanted=list(dict.fromkeys([torque]+[q for q in standard if q in quantities]+object_losses))
        t,values=extract(point['name'],wanted);last=t>=.2-1e-9;assert last.sum()>=50
        row=dict(point,torque_expression=torque,last_cycle_average_torque_Nm=float(np.trapezoid(values[torque][last],t[last])/(t[last][-1]-t[last][0])),
            torque_min_Nm=float(min(values[torque][last])),torque_max_Nm=float(max(values[torque][last])),saved_time_points=len(t))
        for field in ['CoreLoss','SolidLoss','StrandedLoss']:
            if field in values:row[field+'_last_cycle_W']=float(np.trapezoid(values[field][last],t[last])/(t[last][-1]-t[last][0]))
        row['object_loss_average_W']={q:float(np.trapezoid(values[q][last],t[last])/(t[last][-1]-t[last][0])) for q in object_losses}
        row['analytical_end_copper_W']=1.5*Rend*point['current']**2;row['analytical_total_copper_W']=1.5*Rtotal*point['current']**2
        if point['current'] and 'StrandedLoss' in values:row['active_copper_resistance_relative_difference']=abs(row['StrandedLoss_last_cycle_W']/(1.5*point['current']**2)-Ractive)/Ractive
        if 'InducedVoltage(PhaseA)' in values:
            tt=t[last];vv=values['InducedVoltage(PhaseA)'][last];span=tt[-1]-tt[0]
            a=2*np.trapezoid(vv*np.cos(2*math.pi*10*tt),tt)/span;b=2*np.trapezoid(vv*np.sin(2*math.pi*10*tt),tt)/span
            row['phase_back_emf_fundamental_peak_V']=float(np.hypot(a,b));row['derived_PM_flux_Wb']=float(np.hypot(a,b)/(2*math.pi*10)) if point['current']==0 else None
        if all(f'InputVoltage(Phase{ph})' in values and f'InputCurrent(Phase{ph})' in values for ph in 'ABC'):
            v=np.array([values[f'InputVoltage(Phase{ph})']+Rend*values[f'InputCurrent(Phase{ph})'] for ph in 'ABC'])
            alpha=2/3*(v[0]-.5*v[1]-.5*v[2]);beta=(v[1]-v[2])/math.sqrt(3)
            row['full_winding_voltage_vector_peak_V']=float(np.hypot(alpha[last],beta[last]).max());row['assumed_200V_bus_voltage_feasible']=row['full_winding_voltage_vector_peak_V']<=200/math.sqrt(3)
        with (ROOT/f"em/{point['name']}_waveforms.csv").open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f);w.writerow(['time_s',*wanted]);w.writerows(np.column_stack([t,*[values[q] for q in wanted]]))
        r['points'].append(row);(ROOT/'em/transient_partial_v4.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
    p={x['name']:x for x in r['points']};a=p['B4_Q80_TimeCoarse'];b=p['B4_Q80_TimeFine'];d=p['B4_Q80_MeshFine']
    r['time_torque_relative_change']=abs(a['last_cycle_average_torque_Nm']-b['last_cycle_average_torque_Nm'])/max(abs(b['last_cycle_average_torque_Nm']),1e-9)
    r['mesh_torque_relative_change']=abs(b['last_cycle_average_torque_Nm']-d['last_cycle_average_torque_Nm'])/max(abs(d['last_cycle_average_torque_Nm']),1e-9)
    r['loss_relative_changes']={field:dict(time=abs(a[field]-b[field])/max(abs(b[field]),1e-9),mesh=abs(b[field]-d[field])/max(abs(d[field]),1e-9)) for field in ['CoreLoss_last_cycle_W','SolidLoss_last_cycle_W','StrandedLoss_last_cycle_W'] if field in a and field in b and field in d}
    r['status']='CONDITIONAL_ROTATING_FIELD_AND_LOSS_STUDY_COMPLETE'
except Exception as e:r.update(status='FAILED_OR_PARTIAL',stage=stage,error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:r['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
        except Exception as e:r['save_error']=str(e)
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    r['elapsed_s']=time.time()-start;(ROOT/'em/transient_loss_receipt_v4.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k in ['status','stage','error','time_torque_relative_change','mesh_torque_relative_change']},ensure_ascii=True))
if r['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
