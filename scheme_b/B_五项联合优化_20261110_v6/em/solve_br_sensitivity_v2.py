"""Three actual magnetostatic solves, no invented temperature-to-Br mapping."""
from pathlib import Path
import sys,os,time,re,shutil,traceback,math,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
source=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map/B4_DQ_map.aedt')
folder=WORK/'em/br_sensitivity_v2';folder.mkdir(exist_ok=False);project=folder/'B6_Br_sensitivity_v2.aedt';shutil.copy2(source,project)
dq=read(OLD/'em/dq_map_receipt.json');eq=np.array([-dq['axes']['d'][1],dq['axes']['d'][0]]);ab=80*eq;currents=dict(zip('ABC',[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]))
plan=dict(utc=utc(),Br_multipliers=[1,.9,.85],id_A=0,iq_A=80,phase_peak_A=80,conditional_PM_only=True,
 temperature_C_mapping_unavailable=True,native_SI_saved_project_readback_required=True,baseline_torque_relative_tolerance=.01,no_loss_or_demagnetization_rating_claim=True,steel_mesh_mm=2,airgap_mesh_mm=.2,energy_target_percent=.5,solver_timeout_per_point_s=900,source_sha256=sha(source))
write(ROOT/'config/br_sensitivity_protocol_v2.json',plan)
app=None;start=time.monotonic();result=dict(status='RUNNING',project=str(project),plan=plan,points=[])
def number(value):return float(re.match(r'[-+0-9.eE]+',str(value)).group())

def native_coercivity(path,material):
 text=Path(path).read_text(encoding='utf-8',errors='strict')
 block=re.search(r"\$begin\s+'"+re.escape(material)+r"'(.+?)\$end\s+'"+re.escape(material)+r"'",text,re.S|re.I)
 assert block,material
 mag=re.search(r"Magnitude='([^']+)'",block.group(1));assert mag
 literal=mag.group(1);assert literal.endswith('A_per_meter'),literal
 value=float(literal[:-len('A_per_meter')])
 directions=[float(re.search(r"DirComp"+str(i)+r"='([^']+)'",block.group(1)).group(1)) for i in range(1,4)]
 return [value,*directions]

try:
 app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
 pm=[n for n in app.modeler.object_names if n.startswith('PM')];assert len(pm)==12
 initial={}
 for name in pm:
  material=app.modeler[name].material_name;v=native_coercivity(project,material)
  assert -1e6<v[0]<-8e5,(material,v)
  initial[material]=v
 result['original_native_coercivity_SI']=initial
 for phase,current in currents.items():app['I_'+phase]=f'{current:.16g}A'
 windings={b.name:str(b.props.get('Current','')) for b in app.boundaries if b.name in ['PhaseA','PhaseB','PhaseC']}
 assert len(windings)==3 and all('I_'+ph in windings['Phase'+ph] for ph in 'ABC'),windings
 result['actual_current_bindings']=windings;result['actual_phase_current_A']=currents
 for fraction in plan['Br_multipliers']:
  for material,v in initial.items():
   assert app.materials[material].set_magnetic_coercivity(fraction*v[0],*v[1:])
  app.save_project()
  actual_native={material:native_coercivity(project,material) for material in initial}
  for material,v in initial.items():
   assert np.allclose(actual_native[material],[fraction*v[0],*v[1:]],rtol=1e-10,atol=1e-8),(material,actual_native[material],v)
  name=f'B6v2_Br{round(100*fraction):03d}';setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update();app.save_project()
  assert app.validate_simple()==1;begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
  while app.desktop_class.are_there_simulations_running:
   if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Declared field point timeout')
   write(ROOT/'evidence/br_sensitivity_progress_v2.json',dict(stage=name,elapsed_s=time.monotonic()-start,point_elapsed_s=time.monotonic()-begin));time.sleep(3)
  convergence=ROOT/'em'/(name+'_convergence.txt');app.export_convergence(name,output_file=str(convergence));text=convergence.read_text(encoding='utf-8',errors='replace');match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text);assert match and all(float(x.strip())<=.5 for x in match.groups()),'Energy convergence not confirmed'
  q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=name+' : LastAdaptive');_,torque=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True)
  scalar_torque=float(np.ravel(torque)[0]);reference_torque=next(p['torque_Nm'] for p in dq['points'] if p['id_A']==0 and p['iq_A']==80)
  assert np.isfinite(scalar_torque) and scalar_torque*reference_torque>0 and abs(scalar_torque)<1.2*abs(reference_torque),(scalar_torque,reference_torque)
  if fraction==1:assert abs(scalar_torque-reference_torque)/abs(reference_torque)<.01,'Baseline did not reproduce original dq80 torque within preregistered1percent'
  result['last_native_material_SI_readback']=actual_native
  row=dict(setup=name,Br_multiplier=fraction,torque_Nm=float(np.ravel(torque)[0]),actual_phase_peak_A=80,actual_binding_checked=True,energy_converged=True,solver_elapsed_s=time.monotonic()-begin)
  result['points'].append(row);write(ROOT/'em/br_partial_v2.json',result);print('BR_POINT '+json.dumps(row),flush=True)
 result.update(status='COMPLETE_CONDITIONAL_BR_SENSITIVITY_SOLVES',real_temperature_identification=False,demagnetization_rating=False,thermal_loss_curves_verified=False)
except Exception as exc:result.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:app.save_project();app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as exc:result['close_error']=str(exc)
 result['elapsed_s']=time.monotonic()-start;write(ROOT/'em/br_sensitivity_receipt_v2.json',result)
if result['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
