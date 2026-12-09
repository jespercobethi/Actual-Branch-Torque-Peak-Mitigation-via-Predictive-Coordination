"""Four new dq points, independent native project and field reread per point."""
from pathlib import Path
import sys,os,time,re,shutil,math,traceback,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
from energy_map import flux
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
locked=read(ROOT/'config/frozen_energy_map.json');map_hash=sha(ROOT/'config/frozen_energy_map.json');spec=read(ROOT/'config/v10_protocol.json')['magnetic'];old=read(OLD/'em/dq_map_receipt.json')
source=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map/B4_DQ_map.aedt');source_hash=sha(source);geom=build_geometry(read(PREV/'config/conditional_motor_library_v2.json'));ed=np.array(old['axes']['d']);eq=np.array([-ed[1],ed[0]])
folder=WORK/'em/energy_holdout';folder.mkdir(exist_ok=False);c=np.asarray(locked['coefficients']);terms=[tuple(t) for t in locked['powers']]
write(ROOT/'config/energy_validation_details.json',dict(status='BEFORE_ANY_NEW_FEA_OUTCOME',utc=utc(),map_sha256=map_hash,source_project_sha256=source_hash,
 points=spec['independent_Maxwell_dq_points_A'],torque_formula='4.5*(lambda_d*iq-lambda_q*id), no fitted torque/cogging correction',
 baseline_field_frame='Frozen original open-circuit d/q axes, fixed rotor angle',maximum_adaptive_passes=12,energy_target_percent=.5,cores=1,timeout_per_point_s=900,
 flux_relative_denominator_floor_Wb=.05,flux_native_reopen_tolerance_Wb=1e-7,torque_native_reopen_tolerance_Nm=.001,new_field_points_not_used_for_model_refit=True))
app=None;started=time.monotonic();report=dict(status='RUNNING',source_project_sha256=source_hash,map_sha256=map_hash,points=[])
def field_flux(app,setup,areas,pointdir,prefix):
 phase=dict.fromkeys('ABC',0.);raw=[];fr=app.ofieldsreporter;variation=[]
 for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
 for coil in geom['coils']:
  fr.CalcStack('clear');fr.EnterQty('A');fr.CalcOp('ScalarZ');fr.EnterSurf(coil['name']);fr.CalcOp('Integrate')
  file=pointdir/(prefix+'_'+coil['name']+'.fld');fr.CalculatorWrite(str(file),['Solution:=',setup+' : LastAdaptive'],variation)
  value=float(file.read_text(encoding='utf-8-sig').splitlines()[-1].strip());contribution=value/areas[coil['name']]*.18*coil['turns']*coil['polarity'];phase[coil['phase']]+=contribution
  raw.append(dict(coil=coil['name'],area_m2=areas[coil['name']],Az_integral=value,phase_contribution_Wb=contribution))
 abc=np.array([phase[ph] for ph in 'ABC']);ab=np.array([2/3*(abc[0]-.5*abc[1]-.5*abc[2]),(abc[1]-abc[2])/math.sqrt(3)])
 return np.array([ab@ed,ab@eq]),raw
def torque(app,setup):
 q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=setup+' : LastAdaptive');assert q,'Missing native solved data';_,v=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True);return float(np.ravel(v)[0])
try:
 for index,(id_,iq) in enumerate(spec['independent_Maxwell_dq_points_A'],1):
  name=f'EnergyHoldout{index:02d}';pointdir=folder/name;pointdir.mkdir();project=pointdir/(name+'.aedt');shutil.copy2(source,project)
  app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
  assert len(app.modeler.object_names)==88 and all(g['name'] in app.modeler.object_names for g in geom['coils']);assert len(geom['coils'])==72
  ab=id_*ed+iq*eq;currents=dict(zip('ABC',[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]))
  assert abs(np.sqrt(2/3*sum(v*v for v in currents.values()))-np.hypot(id_,iq))<1e-8 and np.hypot(id_,iq)<80
  for ph,v in currents.items():app['I_'+ph]=f'{v:.16g}A'
  bindings={b.name:str(b.props.get('Current','')) for b in app.boundaries if b.name in ['PhaseA','PhaseB','PhaseC']};assert len(bindings)==3 and all('I_'+ph in bindings['Phase'+ph] for ph in 'ABC')
  areas={g['name']:app.modeler[g['name']].faces[0].area*1e-6 for g in geom['coils']}
  setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update();app.save_project();assert app.validate_simple()==1
  begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
  while app.desktop_class.are_there_simulations_running:
   if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Per-point900s lease')
   write(ROOT/'evidence/energy_Maxwell_progress.json',dict(stage=name,completed=len(report['points']),planned=4,elapsed_s=time.monotonic()-started,point_elapsed_s=time.monotonic()-begin));time.sleep(3)
  convergence=ROOT/'em'/(name+'_convergence.txt');app.export_convergence(name,output_file=str(convergence));match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',convergence.read_text(encoding='utf-8',errors='replace'));assert match and all(float(v.strip())<=.5 for v in match.groups())
  actual,raw=field_flux(app,name,areas,pointdir,'solved');T=torque(app,name);prediction=flux([[id_,iq]],c,terms)[0];Tmodel=4.5*(prediction[0]*iq-prediction[1]*id_);error=float(np.linalg.norm(prediction-actual)/max(np.linalg.norm(actual),.05));torque_error=abs(Tmodel-T)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);reread,raw2=field_flux(app,name,areas,pointdir,'reopened');Tr=torque(app,name);assert abs(reread-actual).max()<1e-7 and abs(Tr-T)<.001
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
  row=dict(point=index,id_A=id_,iq_A=iq,current_vector_A=float(np.hypot(id_,iq)),actual_phase_currents_A=currents,bindings=bindings,lambda_actual_Wb=actual.tolist(),lambda_prediction_Wb=prediction.tolist(),flux_vector_relative_error=error,torque_FEA_Nm=T,torque_model_Nm=float(Tmodel),torque_consistency_difference_Nm=float(torque_error),flux_pass=bool(error<=.03),torque_consistency_pass=bool(torque_error<=max(.5,.05*abs(T))),native_reopened_flux_Wb=reread.tolist(),native_reopened_torque_Nm=Tr,maximum_reopened_flux_difference_Wb=float(abs(reread-actual).max()),project=str(project),project_sha256=digest,project_unchanged_by_reopen=True,energy_converged=True,raw_coil_integrals=raw)
  report['points'].append(row);write(ROOT/'em/energy_holdout_partial.json',report);print('ENERGY_FEA_POINT '+str(index)+' relative_flux_error='+str(error),flush=True)
 report.update(status='ALL4_INDEPENDENT_FEA_POINTS_SOLVED_CLOSED_REOPENED',flux_validation_pass=all(p['flux_pass'] for p in report['points']),torque_consistency_pass=all(p['torque_consistency_pass'] for p in report['points']),original_Mf_replaced=False,real_motor_rating_complete=False,rotor_angle_temperature_or_loss_coverage_complete=False)
except Exception as e:report.update(status='FAILED_OR_PARTIAL',error=str(e),traceback=traceback.format_exc())
finally:
 if app:
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as e:report['close_error']=str(e)
 report['elapsed_s']=time.monotonic()-started;report['map_unchanged']=sha(ROOT/'config/frozen_energy_map.json')==map_hash;report['source_unchanged']=sha(source)==source_hash;write(ROOT/'em/energy_holdout_receipt.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
