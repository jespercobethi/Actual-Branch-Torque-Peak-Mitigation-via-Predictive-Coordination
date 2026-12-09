"""Frozen local-angle surrogate versus new native Maxwell fields, not a refit."""
from pathlib import Path
import sys,os,time,re,shutil,math,traceback,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from local_angle_energy import evaluate
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
spec=read(ROOT/'config/local_angle_protocol.json');model=read(ROOT/'config/frozen_local_angle_model.json');model_hash=sha(ROOT/'config/frozen_local_angle_model.json')
reference=read(ROOT/'reports/magnet_coordinate_preflight.json');source=Path(reference['source']);source_hash=sha(source);assert source_hash==reference['source_sha256']
geom=build_geometry(read(PREV/'config/conditional_motor_library_v2.json'));old=read(OLD/'em/dq_map_receipt.json');ed0=np.asarray(old['axes']['d'])
folder=WORK/'em/local_angle_validation';folder.mkdir(exist_ok=False);started=time.monotonic();app=None
report=dict(status='RUNNING',utc=utc(),model_sha256=model_hash,source_sha256=source_hash,points=[],rating_basis_sha256=sha(ROOT/'config/selected_rating_basis_20261111.json'))
write(ROOT/'config/angle_field_execution_freeze.json',dict(utc=utc(),before_outcomes=True,model_sha256=model_hash,source_sha256=source_hash,points=[spec['baseline_reproduction']]+spec['new_test_points'],maximum_passes=12,energy_target_percent=.5,maximum_s_per_point=900,rotor_geometry_and_PM_global_directions_rotate_mechanical=True,current_frame_rotates_electrical=True,baseline_torque_reference_Nm=130.577653737,baseline_torque_relative_limit=.01,baseline_flux_limit=.03))

def native_vectors(project):
 text=project.read_text(encoding='utf-8');rows=[]
 for m in reference['magnets']:
  name=m['material'];b=re.search(r"\$begin\s+'"+re.escape(name)+r"'(.+?)\$end\s+'"+re.escape(name)+r"'",text,re.S|re.I);assert b
  magnitude=re.search(r"Magnitude='([^']+)'",b.group(1)).group(1);assert magnitude.endswith('A_per_meter')
  vector=[float(re.search(r"DirComp"+str(k)+r"='([^']+)'",b.group(1)).group(1)) for k in [1,2,3]]
  rows.append(dict(object=m['object'],material=name,magnitude_A_m=float(magnitude[:-len('A_per_meter')]),direction=vector))
 return rows

def field_flux(app,setup,areas,pointdir,prefix,ed):
 phase=dict.fromkeys('ABC',0.);raw=[];fr=app.ofieldsreporter;variation=[]
 for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
 for coil in geom['coils']:
  fr.CalcStack('clear');fr.EnterQty('A');fr.CalcOp('ScalarZ');fr.EnterSurf(coil['name']);fr.CalcOp('Integrate')
  file=pointdir/(prefix+'_'+coil['name']+'.fld');fr.CalculatorWrite(str(file),['Solution:=',setup+' : LastAdaptive'],variation)
  value=float(file.read_text(encoding='utf-8-sig').splitlines()[-1].strip());contribution=value/areas[coil['name']]*.18*coil['turns']*coil['polarity'];phase[coil['phase']]+=contribution
  raw.append(dict(coil=coil['name'],area_m2=areas[coil['name']],Az_integral=value,phase_contribution_Wb=contribution))
 abc=np.asarray([phase[ph] for ph in 'ABC']);ab=np.asarray([2/3*(abc[0]-.5*abc[1]-.5*abc[2]),(abc[1]-abc[2])/math.sqrt(3)]);eq=np.asarray([-ed[1],ed[0]])
 return np.asarray([ab@ed,ab@eq]),raw

def torque(app,setup):
 q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=setup+' : LastAdaptive');assert q
 _,v=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True);return float(np.ravel(v)[0])

try:
 for index,(id_,iq,theta_deg) in enumerate([spec['baseline_reproduction']]+spec['new_test_points']):
  name=f'LocalAngle{index:02d}';pointdir=folder/name;pointdir.mkdir();project=pointdir/(name+'.aedt');shutil.copy2(source,project);theta=math.radians(theta_deg)
  app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
  assert len(app.modeler.object_names)==88;assert app.modeler.set_working_coordinate_system('Global')
  R=np.array([[math.cos(theta),-math.sin(theta),0],[math.sin(theta),math.cos(theta),0],[0,0,1]])
  if theta_deg:assert app.modeler.rotate(['RotorSteel']+[m['object'] for m in reference['magnets']],axis='Z',angle=theta_deg,units='deg')
  expected=[]
  for m in reference['magnets']:
   v=R@np.asarray(m['global_direction']);app.modeler[m['object']].part_coordinate_system='Global'
   assert app.materials[m['material']].set_magnetic_coercivity(m['magnitude_A_m'],float(v[0]),float(v[1]),float(v[2]))
   expected.append((m,v))
  Re=np.array([[math.cos(3*theta),-math.sin(3*theta)],[math.sin(3*theta),math.cos(3*theta)]]);ed=Re@ed0;eq=np.array([-ed[1],ed[0]]);ab=id_*ed+iq*eq
  currents=dict(zip('ABC',[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]));assert np.hypot(id_,iq)<=80
  for ph,v in currents.items():app['I_'+ph]=f'{v:.16g}A'
  bindings={b.name:str(b.props.get('Current','')) for b in app.boundaries if b.name in ['PhaseA','PhaseB','PhaseC']};assert len(bindings)==3 and all('I_'+ph in bindings['Phase'+ph] for ph in 'ABC')
  areas={g['name']:app.modeler[g['name']].faces[0].area*1e-6 for g in geom['coils']}
  setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update();app.save_project();assert app.validate_simple()==1
  actual_vectors=native_vectors(project)
  for row,(m,v) in zip(actual_vectors,expected):assert abs(row['magnitude_A_m']-m['magnitude_A_m'])<1e-6 and abs(np.asarray(row['direction'])-v).max()<1e-10
  begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
  while app.desktop_class.are_there_simulations_running:
   if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Per-point900s lease')
   write(ROOT/'evidence/angle_Maxwell_progress.json',dict(stage=name,completed=len(report['points']),planned=5,elapsed_s=time.monotonic()-started,point_elapsed_s=time.monotonic()-begin));time.sleep(3)
  convergence=ROOT/'em'/(name+'_convergence.txt');app.export_convergence(name,output_file=str(convergence));match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',convergence.read_text(encoding='utf-8',errors='replace'));assert match and all(float(v.strip())<=.5 for v in match.groups())
  actual,raw=field_flux(app,name,areas,pointdir,'solved',ed);T=torque(app,name);prediction,L,Tmodel=evaluate([[id_,iq]],[theta],model);prediction=prediction[0];Tmodel=float(Tmodel[0]);error=float(np.linalg.norm(prediction-actual)/max(np.linalg.norm(actual),.05));torque_error=abs(Tmodel-T)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);reread,raw2=field_flux(app,name,areas,pointdir,'reopened',ed);Tr=torque(app,name);assert abs(reread-actual).max()<1e-7 and abs(Tr-T)<.001
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
  row=dict(point=index,id_A=id_,iq_A=iq,theta_mechanical_deg=theta_deg,current_frame_d=ed.tolist(),actual_phase_currents_A=currents,bindings=bindings,native_magnet_vectors=actual_vectors,lambda_actual_Wb=actual.tolist(),lambda_prediction_Wb=prediction.tolist(),flux_vector_relative_error=error,torque_FEA_Nm=T,torque_model_Nm=Tmodel,torque_difference_Nm=torque_error,flux_pass=bool(error<=.03),torque_pass=bool(torque_error<=max(.5,.05*abs(T))),reopened_flux_Wb=reread.tolist(),reopened_torque_Nm=Tr,project=str(project),project_sha256=digest,project_unchanged_by_reopen=True,energy_converged=True,raw_coil_integrals=raw)
  report['points'].append(row);write(ROOT/'em/local_angle_partial.json',report);print('LOCAL_ANGLE_FIELD '+str(index)+' torque='+str(T)+' flux_error='+str(error),flush=True)
  if index==0:
   assert abs(T-130.577653737)/130.577653737<=.01,'Baseline changed; stop before fresh angles'
   assert error<=.03,'Baseline flux reproduction failed'
 report.update(status='ALL5_NATIVE_FIELDS_SOLVED_AND_REOPENED',new_angle_flux_pass=all(p['flux_pass'] for p in report['points'][1:]),new_angle_torque_pass=all(p['torque_pass'] for p in report['points'][1:]),global_periodic_map_validated=False,real_motor_rating_complete=False)
except Exception as e:report.update(status='FAILED_OR_PARTIAL',error=str(e),traceback=traceback.format_exc())
finally:
 if app:
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as e:report['close_error']=str(e)
 report.update(elapsed_s=time.monotonic()-started,model_unchanged=sha(ROOT/'config/frozen_local_angle_model.json')==model_hash,source_unchanged=sha(source)==source_hash);write(ROOT/'em/local_angle_validation_receipt.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
