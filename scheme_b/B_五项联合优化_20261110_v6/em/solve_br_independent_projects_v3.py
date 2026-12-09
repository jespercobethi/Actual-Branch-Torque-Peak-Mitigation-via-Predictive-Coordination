"""One immutable material state and one solved setup per Maxwell project."""
from pathlib import Path
import sys,os,time,re,shutil,traceback,math,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
source=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map/B4_DQ_map.aedt');source_sha=sha(source)
folder=WORK/'em/br_independent_v3';folder.mkdir(exist_ok=False)
dq=read(OLD/'em/dq_map_receipt.json');reference_torque=next(p['torque_Nm'] for p in dq['points'] if p['id_A']==0 and p['iq_A']==80)
eq=np.array([-dq['axes']['d'][1],dq['axes']['d'][0]]);ab=80*eq;currents=dict(zip('ABC',[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]))
geometry=build_geometry(read(PREV/'config/conditional_motor_library_v2.json'))
plan=dict(status='DECLARED_BEFORE_INDEPENDENT_PROJECT_SOLVES',utc=utc(),fractions=[1,.9,.85],source=str(source),source_sha256=source_sha,expected_baseline_torque_Nm=reference_torque,baseline_relative_tolerance=.01,
 independent_project_per_material_state=True,native_reopen_required=True,native_reopen_tolerance_Nm=.001,native_saved_signed_SI_check_before_every_solve=True,
 solver_energy_target_percent=.5,solver_timeout_per_point_s=900,cores=1,phase_peak_A=80,id_A=0,iq_A=80,
 no_Br_temperature_or_demagnetization_rating_claim=True,failed_multi_point_reopen_evidence_retained=True)
write(ROOT/'config/br_independent_v3_protocol.json',plan)
def native(path,material):
 text=Path(path).read_text(encoding='utf-8');block=re.search(r"\$begin\s+'"+re.escape(material)+r"'(.+?)\$end\s+'"+re.escape(material)+r"'",text,re.S|re.I);assert block
 literal=re.search(r"Magnitude='([^']+)'",block.group(1)).group(1);assert literal.endswith('A_per_meter')
 return [float(literal[:-len('A_per_meter')]),*[float(re.search(r"DirComp"+str(i)+r"='([^']+)'",block.group(1)).group(1)) for i in range(1,4)]]
def open_project(path):return Maxwell2d(project=str(path),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
def read_torque(app,name):
 data=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=name+' : LastAdaptive');assert data,'Native cached solution unavailable'
 _,value=data.get_expression_data('RotorTorque.Torque',convert_to_SI=True);return float(np.ravel(value)[0])
app=None;start=time.monotonic();result=dict(status='RUNNING',plan=plan,points=[])
try:
 ref=folder/'GeometrySource.aedt';shutil.copy2(source,ref);app=open_project(ref);expected_names=sorted(app.modeler.object_names);app.release_desktop(close_projects=True,close_desktop=True);app=None
 result['static_reference_object_count']=len(expected_names);result['static_reference_object_names']=expected_names
 for fraction in plan['fractions']:
  name=f'B6v3_Br{round(100*fraction):03d}';point_dir=folder/name;point_dir.mkdir();project=point_dir/(name+'.aedt');shutil.copy2(source,project);app=open_project(project)
  assert sorted(app.modeler.object_names)==expected_names and all(c['name'] in expected_names for c in geometry['coils'])
  pm=[n for n in expected_names if n.startswith('PM')];assert len(pm)==12 and len(geometry['coils'])==72
  initial={}
  for obj in pm:
   material=app.modeler[obj].material_name;v=native(project,material);assert -1e6<v[0]<-8e5;initial[material]=v
  for phase,current in currents.items():app['I_'+phase]=f'{current:.16g}A'
  bindings={b.name:str(b.props.get('Current','')) for b in app.boundaries if b.name in ['PhaseA','PhaseB','PhaseC']};assert len(bindings)==3 and all('I_'+p in bindings['Phase'+p] for p in 'ABC')
  for material,v in initial.items():assert app.materials[material].set_magnetic_coercivity(fraction*v[0],*v[1:])
  setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update();app.save_project()
  actual={material:native(project,material) for material in initial}
  for material,v in initial.items():assert np.allclose(actual[material],[fraction*v[0],*v[1:]],rtol=1e-10,atol=1e-8)
  assert app.validate_simple()==1;begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
  while app.desktop_class.are_there_simulations_running:
   if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared900s per point')
   write(ROOT/'evidence/br_independent_v3_progress.json',dict(stage=name,completed=len(result['points']),elapsed_s=time.monotonic()-start,point_elapsed_s=time.monotonic()-begin));time.sleep(3)
  convergence=ROOT/'em'/(name+'_convergence.txt');app.export_convergence(name,output_file=str(convergence));text=convergence.read_text(encoding='utf-8',errors='replace');match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text);assert match and all(float(v.strip())<=.5 for v in match.groups())
  torque=read_torque(app,name);assert np.isfinite(torque) and torque*reference_torque>0 and abs(torque)<1.2*abs(reference_torque)
  if fraction==1:assert abs(torque-reference_torque)/abs(reference_torque)<.01
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  app=open_project(project);assert sorted(app.modeler.object_names)==expected_names;reopened=read_torque(app,name);assert abs(torque-reopened)<.001
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
  row=dict(setup=name,Br_multiplier=fraction,torque_Nm=torque,native_reopened_torque_Nm=reopened,readback_difference_Nm=abs(torque-reopened),project=str(project),project_sha256=digest,project_unchanged_by_readback=True,
   native_saved_coercivity_SI=actual,actual_current_bindings=bindings,actual_phase_current_A=currents,actual_phase_peak_A=80,energy_converged=True,geometry_matches_static_source=True,object_count=len(expected_names),coil_sides=72,magnets=12,elapsed_s=time.monotonic()-begin)
  result['points'].append(row);write(ROOT/'em/br_independent_v3_partial.json',result);print('BR_V3_POINT '+json.dumps(dict(fraction=fraction,torque_Nm=torque,reopened_Nm=reopened)),flush=True)
 result.update(status='PASS_THREE_INDEPENDENT_NATIVE_PROJECTS_SOLVED_CLOSED_REOPENED',actual_motor_rating_complete=False,temperature_curve_identified=False,demagnetization_verified=False)
except Exception as e:result.update(status='FAILED_OR_PARTIAL',error=str(e),traceback=traceback.format_exc())
finally:
 if app:
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as e:result['close_error']=str(e)
 result['elapsed_s']=time.monotonic()-start;result['original_source_unchanged']=sha(source)==source_sha;write(ROOT/'em/br_independent_v3_receipt.json',result)
if result['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
