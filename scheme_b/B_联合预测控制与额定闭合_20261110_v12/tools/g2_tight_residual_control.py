from g2_common import *
from g2_transient_post import extract
import shutil,traceback
assert read(E2/'segmented_baseline_controlled_stop.json')['G1_unchanged']
folder=W2/'models/ResidualControl20C';folder.mkdir(exist_ok=False);project=folder/'ResidualControl20C.aedt'
source=W2/'models/RotatingAH20C/RotatingAH20C.aedt';shutil.copyfile(source,project)
protocol=dict(utc=utc(),before_outcomes=True,change_only='NonlinearSolverResidual0.005->1e-7',
  old_physics_and_segmented_band_preserved=True,dt_s=.000125,mesh_level=2,steel_mm=3,gap_mm=.33,I_A=80,T_C=20,
  stop_s=.2,residual=1e-7,original_loss5percent_and_periodicity1percent_gates_unchanged=True,new_setup_no_old_solution_reuse=True)
write(D2/'tight_residual_control_protocol.json',protocol);app=None;report=dict(utc=utc(),status='RUNNING',protocol=protocol)
try:
 app=setup_aedt()(project=str(project),design='G2Sector',solution_type='TransientXY',version='2024.2',non_graphical=True,new_desktop=True)
 for n in list(app.setup_names):assert app.delete_setup(n)
 app['G2_Ipk']='80A';mesh={m.name:m for m in app.mesh.meshoperations};mesh['MotorLength'].props['MaxLength']='3mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']='.33mm';mesh['AirgapLength'].update()
 s=app.create_setup('Tight125us');s.auto_update=False;s.props['TimeIntegrationMethod']='BackwardEuler';s.props['NonlinearSolverResidual']='1e-7';s.props['StopTime']='.2s';s.props['TimeStep']='.000125s';s.props['SaveFieldsType']='None';s.props['OutputError']=True;s.props['OutputPerObjectCoreLoss']=True;s.props['OutputPerObjectSolidLoss']=True;assert s.update();s.auto_update=True;app.save_project();assert app.validate_simple()==1
 begin=time.monotonic();assert app.analyze_setup('Tight125us',cores=4,tasks=1,blocking=False);time.sleep(3)
 while app.desktop_class.are_there_simulations_running:
  if time.monotonic()-begin>7200:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Tight control7200s')
  progress('TIGHT_NONLINEAR_CONTROL_SOLVING',elapsed_s=time.monotonic()-begin);time.sleep(10)
 row=extract(app,'Tight125us',20,80,.2,folder);report.update(status='TIGHT_RESIDUAL_CONTROL_COMPLETE',row=row,project=str(project),solver_elapsed_s=time.monotonic()-begin)
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'tight_residual_control.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('TIGHT_RESIDUAL_CONTROL_COMPLETE',core_W=row['core_auxiliary_W'],PM_W=row['PM_resolved_eddy_W'],periodic=row['periodicity_pass'])
