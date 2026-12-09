from g2_common import *
from g2_transient_post import extract
import math,numpy as np,shutil,traceback
assert read(P2/'AH_static_study.json')['all_mesh_and_L_gates_pass']
assert read(P2/'AH_static_study.json')['all_temperature_holdouts_pass']
assert read(P2/'motion_preflight_v2.json')['status'].startswith('PASS')
assert not (P2/'transient_study.json').exists()
protocol=dict(utc=utc(),before_steady_rotating_outcomes=True,
 design_id=read(D2/'motor_definition_v2_AH.json')['design_id'],temperatures_C=[20,120],current_dq_A=[0,80],rpm=200,DC_bus_V=200,
 temporal_levels_s=[.00025,.000125,.0000625,.00003125],minimum_two_temporal_levels=True,
 spatial_levels=[[5,.5],[3,.33],[2,.2],[1.5,.133],[1,.1]],minimum_three_spatial_levels=True,
 reference_spatial_level_for_temporal=2,common_motion_band_segments_full_equivalent=1200,
 initial_stop_s=.1,periodicity_extensions_s=[.15,.2],periodicity_rule='Final two0.05s half electrical cycles: torque/dqflux wave RMS and all mean torque/loss/dqflux repeat within1%',
 torque_flux_change_limit=.02,loss_change_limit=.05,coreloss_is_auxiliary_not_in_field=True,
 no_load='Finest accepted spatial/time case at each temperature for backEMF,cogging and loss characterization; rated80A cases carry the formal time/mesh loss study',
 copper='50percent homogenized stranded region; total winding resistance includes named0.35m end-turn length',
 copper_R_crosscheck_limit=.05,mean_torque_flux_crosscheck_limit=.05,field_power_balance_limit=.05,
 actual_current_error_A_max=1e-3,phase_voltage_peak_limit_V=200/math.sqrt(3),
 minimum_heat_model_or_real_rating_claim=False,cores=4,
 hot_final_fields='Every50steps for finite angle-dependent H-parallel screening; not a continuous or real-batch guarantee',
 scope='One selected numerical design; no G1 Mf/controller parameter replacement')
write(D2/'transient_protocol.json',protocol)
report=dict(utc=utc(),status='RUNNING',protocol=protocol,points=[],temperature_studies=[],projects=[]);app=None;started=time.monotonic()

def changes(a,b):
 r={}
 for key in ['torque_average_Nm','mean_lambda_d_Wb','mean_lambda_q_Wb']:
  r[key]=abs(a[key]-b[key])/max(abs(b[key]),.001 if 'lambda' in key else 1.)
 for key in ['core_auxiliary_W','PM_resolved_eddy_W','copper_active_native_W']:
  r[key]=abs(a[key]-b[key])/max(abs(b[key]),1e-4)
 return dict(relative_changes=r,passed=all(v<=(.05 if key.endswith('_W') else .02) for key,v in r.items()))

try:
 for T in [20,120]:
  folder=W2/'models'/f'RotatingAH{T}C';folder.mkdir(exist_ok=False);project=folder/f'RotatingAH{T}C.aedt'
  source=W2/'models/MotionAH20/MotionAH20.aedt';shutil.copyfile(source,project)
  app=setup_aedt()(project=str(project),design='G2Sector',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
  for name in list(app.setup_names):assert app.delete_setup(name)
  assert app.symmetry_multiplier==6
  c=read(D2/'motor_definition_v2_AH.json');record=read(W2/'materials'/f'N38AH_{T}C.json')
  coils=[n for n in app.modeler.object_names if n.startswith('Coil')];pms=[n for n in app.modeler.object_names if n.startswith('PM')]
  copper=app.materials.add_material(f'G2_FinalCuFill50_{T}C');copper.permeability=1;copper.conductivity=.5*58e6/(1+.00393*(T-20));copper.mass_density=.5*8960
  assert app.assign_material(coils,copper.name)
  for name in coils:app.modeler[name].solve_inside=True
  frames={}
  for name in pms:
   frame=app.modeler[name].part_coordinate_system;assert frame.startswith('G2_CS_')
   material=app.materials.add_material(f'G2_FinalN38AH_{T}C_'+name);material.permeability=record['BH_points'];material.conductivity=1/(180e-8);material.mass_density=7500
   material.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],1,0,0)
   assert app.assign_material([name],material.name);app.modeler[name].solve_inside=True;app.modeler[name].part_coordinate_system=frame;frames[name]=frame
  assert app.eddy_effects_on(pms,True)
  bindings={}
  for ph,shift in zip('ABC',['','-120deg','+120deg']):
   b=next(b for b in app.boundaries if b.name=='Phase'+ph);expr=f'G2_Ipk*cos(2*pi*G2_fe*time+G2_thetaq{shift})'
   b.props['Type']='Current';b.props['IsSolid']=False;b.props['Current']=expr;b.props['Resistance']='0ohm';b.props['Inductance']='0H';assert b.update();bindings['Phase'+ph]=dict(b.props)
  mesh={m.name:m for m in app.mesh.meshoperations};counter=0
  def run_point(label,I,dt,level):
   global counter
   counter+=1;name=f'T{T}_{label}_{counter:02d}';steel,gap=protocol['spatial_levels'][level-1]
   app['G2_Ipk']=f'{I}A';mesh['MotorLength'].props['MaxLength']=f'{steel}mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=f'{gap}mm';mesh['AirgapLength'].update()
   s=app.create_setup(name);s.props['TimeIntegrationMethod']='BackwardEuler';s.props['TimeStep']=f'{dt}s';s.props['SaveFieldsType']='None';s.props['OutputError']=True;s.props['OutputPerObjectCoreLoss']=True;s.props['OutputPerObjectSolidLoss']=True
   savefields=T==120 and I==80 and level>=3
   for stop in [.1,.15,.2]:
    s.auto_update=False;s.props['StopTime']=f'{stop}s'
    if savefields:
     s.props['SaveFieldsType']='Every N Steps';s.props['N Steps']='50';s.props['Steps From']='0s';s.props['Steps To']=f'{stop}s'
    assert s.update();s.auto_update=True;assert app.validate_simple()==1;app.save_project()
    progress('ROTATING_FIELD_POINT',name=name,T_C=T,I_A=I,dt_s=dt,spatial_level=level,stop_s=stop)
    begin=time.monotonic();assert app.analyze_setup(name,cores=4,tasks=1,blocking=False);time.sleep(3)
    while app.desktop_class.are_there_simulations_running:
     if time.monotonic()-begin>7200:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Per-rotating-invocation7200s')
     progress('ROTATING_SOLVING',name=name,elapsed_s=time.monotonic()-begin);time.sleep(10)
    row=extract(app,name,T,I,stop,folder);row.update(dt_s=dt,spatial_level=level,steel_mm=steel,gap_mm=gap,solver_elapsed_s=time.monotonic()-begin,
       project=str(project),setup=name,PM_frames=frames,bindings=bindings,symmetry_multiplier=6,field_snapshots_saved=savefields)
    report['points'].append(row);write(P2/'transient_study_partial.json',report)
    if row['periodicity_pass']:return row
    progress('PERIODICITY_NOT_YET_MET_EXTEND',name=name,stop_s=stop,metrics=row['periodicity'])
   raise AssertionError('No periodic state by2electrical cycles; do not treat the last interval as a steady rating')
  temporal=[];accepted_dt=None;timecheck=None
  for dt in protocol['temporal_levels_s']:
   row=run_point('Q80_Time',80.,dt,2);temporal.append(row)
   assert row['active_copper_R_relative_error']<=.05,'Native50percent copper model does not match geometry-derived active resistance'
   assert row['full_terminal_voltage_vector_peak_V']<=200/math.sqrt(3)
   if len(temporal)>1:
    timecheck=changes(temporal[-2],temporal[-1])
    if timecheck['passed']:accepted_dt=dt;break
  assert accepted_dt is not None,'Temporal refinement did not meet original targets'
  coarse=run_point('Q80_Space1',80.,accepted_dt,1);spatial=[coarse,temporal[-1]];accepted_level=None;spacecheck=None
  for level in [3,4,5]:
   row=run_point('Q80_Space'+str(level),80.,accepted_dt,level);spatial.append(row);spacecheck=changes(spatial[-2],spatial[-1])
   if spacecheck['passed']:accepted_level=level;break
  assert accepted_level is not None,'Spatial refinement did not meet original targets'
  noload=run_point('NoLoad',0.,accepted_dt,accepted_level)
  rated=spatial[-1]
  checks=dict(periodic=True,temporal=timecheck['passed'],spatial=spacecheck['passed'],
     copper_R=rated['active_copper_R_relative_error']<=.05,
     voltage=rated['full_terminal_voltage_vector_peak_V']<=200/math.sqrt(3),
     mean_torque_flux=rated['mean_torque_flux_relative_error']<=.05,
     field_power_balance=rated['field_power_balance_relative_error']<=.05,
     no_load_emf=noload['backEMF_vs_static_OC_flux_relative_error']<=.05 and noload['emf_vs_flux_derivative_relative_error']<=.05)
  report['temperature_studies'].append(dict(T_C=T,accepted_dt_s=accepted_dt,accepted_spatial_level=accepted_level,temporal_comparison=timecheck,
    spatial_comparison=spacecheck,rated_name=rated['name'],noload_name=noload['name'],checks=checks,all_checks_pass=all(checks.values())))
  write(P2/'transient_study_partial.json',report);app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None
  report['projects'].append(dict(project=str(project),sha256=sha(project),T_C=T));guard_G1()
 report.update(status='ROTATING_STUDY_COMPLETE',all_original_numerical_gates_pass=all(s['all_checks_pass'] for s in report['temperature_studies']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(elapsed_s=time.monotonic()-started,G1_unchanged=guard_G1());write(P2/'transient_study.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('ROTATING_STUDY_COMPLETE',all_checks_pass=report['all_original_numerical_gates_pass'])
