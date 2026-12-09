from g2_common import *
from g2_sector_builder_AH import clipped
import numpy as np,math,shutil,traceback
assert read(P2/'AH_anchor.json')['all_pass'];folder=W2/'models/MotionAH20';folder.mkdir(exist_ok=False);project=folder/'MotionAH20.aedt'
source=W2/'models/AHAnchorSector/AHAnchorSector.aedt';digest=sha(source);shutil.copyfile(source,project);assert sha(source)==digest and sha(project)==digest
app=None;report=dict(utc=utc(),status='RUNNING',source_project=str(source),source_sha256=digest)
try:
 app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=True)
 for name in list(app.setup_names):assert app.delete_setup(name)
 for b in list(app.boundaries):
  if b.name.startswith('AP'):assert b.delete()
 app.solution_type='TransientXY';assert app.solution_type.startswith('Transient')
 assert app.change_symmetry_multiplier(6) and app.symmetry_multiplier==6
 c=read(D2/'motor_definition_v2_AH.json');geometry=read(D2/'geometry_AH.json');axis=read(D2/'frozen_dq_axis_AH.json')['axis_d']
 coils=[n for n in app.modeler.object_names if n.startswith('Coil')];pms=[n for n in app.modeler.object_names if n.startswith('PM')];assert len(pms)==2
 cu=app.materials.add_material('G2_Cu_Fill50_20C');cu.permeability=1;cu.conductivity=.5*58e6;cu.mass_density=.5*8960;assert app.assign_material(coils,cu.name)
 for name in coils:app.modeler[name].solve_inside=True
 directions={m['name']:np.asarray(m['magnetization_direction']) for m in geometry['magnets']};frames=[]
 record=read(W2/'materials/N38AH_20C.json')
 for name in pms:
  obj=app.modeler[name];center=np.asarray(obj.faces[0].center);desired=directions[name];longest=sorted(obj.edges,key=lambda e:e.length,reverse=True)[:2]
  edge=max(longest,key=lambda e:float((np.asarray(e.midpoint)-center)@desired));v=np.asarray(edge.midpoint)-center;v=v/np.linalg.norm(v);assert v@desired>.99999
  cs=app.modeler.create_face_coordinate_system(face=obj.faces[0],origin=obj.faces[0],axis_position=edge,axis='X',name='G2_CS_'+name);assert cs
  obj.part_coordinate_system=cs.name;mat=app.materials[obj.material_name];assert mat.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],1,0,0)
  frames.append(dict(object=name,body_coordinate_system=cs.name,initial_global_axis=v.tolist(),dot_desired=float(v@desired)))
 app.modeler.set_working_coordinate_system('Global')
 steel=app.materials[app.modeler['Stator'].material_name];loss=read(W2/'materials/DW465_50_source.json')['core_loss_coefficients_library_raw']
 steel.set_electrical_steel_coreloss(kh=loss['kh'],kc=loss['kc'],ke=loss['ke'],kdc=0,cut_depth='0mm')
 assert app.set_core_losses(['Stator','RotorSteel'],core_loss_on_field=False);assert app.eddy_effects_on(pms,True)
 band=app.modeler.create_circle([0,0,0],104.5,num_sides=1200,name='G2_MotionBand',material='vacuum')
 tool=app.modeler.create_polyline([[0,0,0],[1000,0,0],[500,500*math.sqrt(3),0]],cover_surface=True,close_surface=True,name='BandCrop',material='vacuum')
 assert app.modeler.intersect([band.name,tool.name],keep_originals=False);band=app.modeler['G2_MotionBand']
 assert app.modeler.subtract('AirGap',band,keep_originals=True);assert app.modeler.subtract('OuterAir',band,keep_originals=True)
 motion=app.assign_rotate_motion(band.name,coordinate_system='Global',axis='Z',start_position='0deg',has_rotation_limits=False,angular_velocity='200rpm');assert motion
 # Band-side constraints cover the whole rotor region. Nested rotor edges
 # must not receive overlapping independent constraints a second time.
 sides=[{},{}];ignore={'RotorSteel',*pms}
 for name in app.modeler.object_names:
  if name in ignore:continue
  for edge in app.modeler[name].edges:
   verts=[v.position for v in edge.vertices]
   if len(verts)!=2:continue
   for side,ang in enumerate([0.,math.pi/3]):
    ex,ey=math.cos(ang),math.sin(ang)
    if all(abs(ex*v[1]-ey*v[0])<1e-5 and ex*v[0]+ey*v[1]>=-1e-6 for v in verts):
     radii=[math.hypot(*v[:2]) for v in verts];key=tuple(round(x,5) for x in sorted(radii))
     if radii[0]!=radii[1]:sides[side].setdefault(key,dict(id=edge.id,radii=radii))
 assert set(sides[0])==set(sides[1])
 pairs=[]
 for i,key in enumerate(sorted(sides[0])):
  a,b=sides[0][key],sides[1][key];bound=app.assign_master_slave(a['id'],b['id'],reverse_master=a['radii'][0]>a['radii'][1],reverse_slave=b['radii'][0]>b['radii'][1],same_as_master=False,boundary=f'G2AP{i:02d}');assert bound;pairs.append(key)
 app['G2_Ipk']='80A';app['G2_fe']='10Hz';app['G2_thetaq']=f'{math.atan2(axis[1],axis[0])+math.pi/2:.16g}rad';bindings={}
 for ph,shift in zip('ABC',['','-120deg','+120deg']):
  boundary=next(b for b in app.boundaries if b.name=='Phase'+ph);expr=f'G2_Ipk*cos(2*pi*G2_fe*time+G2_thetaq{shift})'
  boundary.props['Type']='Current';boundary.props['Current']=expr;boundary.props['IsSolid']=False;boundary.props['Resistance']='0ohm';boundary.props['Inductance']='0H';assert boundary.update();bindings['Phase'+ph]=dict(boundary.props)
 mesh={m.name:m for m in app.mesh.meshoperations};mesh['MotorLength'].props['MaxLength']='5mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']='.5mm';mesh['AirgapLength'].update()
 setup=app.create_setup('BindingMotionProbe');setup.props['TimeIntegrationMethod']='BackwardEuler';setup.props['StopTime']='0.005s';setup.props['TimeStep']='0.00025s';setup.props['SaveFieldsType']='None';setup.props['OutputError']=True;setup.props['OutputPerObjectCoreLoss']=True;setup.props['OutputPerObjectSolidLoss']=True;assert setup.update()
 app.save_project();validation=app.validate_simple();report.update(validation=validation,PM_frames=frames,bindings=bindings,periodic_radial_intervals_mm=pairs,symmetry_multiplier=app.symmetry_multiplier)
 assert validation==1
 begin=time.monotonic();assert app.analyze_setup('BindingMotionProbe',cores=2,tasks=1,blocking=False);time.sleep(2)
 while app.desktop_class.are_there_simulations_running:
  if time.monotonic()-begin>1200:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Motion preflight1200s')
  progress('MOTION_BINDING_PREFLIGHT_SOLVING',elapsed_s=time.monotonic()-begin);time.sleep(5)
 values={};times=None;wanted=[f'{q}(Phase{ph})' for q in ['InputCurrent','FluxLinkage'] for ph in 'ABC']+[motion.name+'.Position',motion.name+'.Torque','StrandedLoss']
 for q in wanted:
  data=app.post.get_solution_data(expressions=q,setup_sweep_name='BindingMotionProbe : Transient',report_category='Transient',primary_sweep_variable='Time',domain='Sweep');assert data,q
  x,y=data.get_expression_data(q,convert_to_SI=True);x=np.ravel(x);y=np.ravel(y)
  if times is None:times=x
  assert len(times)==len(x) and abs(times-x).max()<1e-12;values[q]=y
 I=np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC']);theta=3*values[motion.name+'.Position']+math.atan2(axis[1],axis[0])
 alpha=2/3*(I[0]-.5*I[1]-.5*I[2]);beta=(I[1]-I[2])/math.sqrt(3);id_=alpha*np.cos(theta)+beta*np.sin(theta);iq=-alpha*np.sin(theta)+beta*np.cos(theta)
 mask=times>0;assert abs(id_[mask]).max()<1e-3 and abs(iq[mask]-80).max()<1e-3
 curve=[dict(time_s=float(t),**{q:float(v[k]) for q,v in values.items()}) for k,t in enumerate(times)]
 report.update(status='PASS_PARTIAL_MOTION_AND_ACTUAL80A_BINDING',project=str(project),motion_name=motion.name,
    max_id_abs_A=float(abs(id_[mask]).max()),max_iq_difference_A=float(abs(iq[mask]-80).max()),traces=curve,
    waveform_scope='Short5ms compatibility/binding test only; not steady torque,loss or time convergence acceptance')
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 if project.is_file():report['project_sha256']=sha(project)
 report.update(G1_unchanged=guard_G1());write(P2/'motion_preflight.json',report)
if not report['status'].startswith('PASS'):raise SystemExit(1)
progress('PARTIAL_MOTION_AND80A_BINDING_PASS')
