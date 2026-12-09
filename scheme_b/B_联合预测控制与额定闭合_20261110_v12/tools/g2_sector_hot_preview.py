from g2_sector_builder import *
from g2_field_utils_v2 import current_frame,extract_static
import traceback
assert read(P2/'sector_validation.json')['all_pass'];folder=W2/'models/Sector120Preview';folder.mkdir(exist_ok=False)
project=folder/'Sector120Preview.aedt';app=None;report=dict(utc=utc(),status='RUNNING')
try:
 app,geometry,model=make_sector(project,120);axis=read(D2/'frozen_dq_axis.json')['axis_d'];current_frame(app,0,80,axis)
 mesh={m.name:m for m in app.mesh.meshoperations};mesh['MotorLength'].props['MaxLength']='2mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']='.2mm';mesh['AirgapLength'].update()
 setup=app.create_setup('HotQ80');setup.props['MaximumPasses']=16;setup.props['MinimumPasses']=2;setup.props['PercentError']=.1;setup.update();assert app.validate_simple()==1;app.save_project()
 begin=time.monotonic();assert app.analyze_setup('HotQ80',cores=4,tasks=1,blocking=False);time.sleep(2)
 while app.desktop_class.are_there_simulations_running:
  if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Hot preview900s')
  progress('HOT_Q80_PREVIEW_SOLVING',elapsed_s=time.monotonic()-begin);time.sleep(5)
 fields=extract_static(app,'HotQ80',folder,axis,geometry,read(D2/'motor_definition.json'),with_demag=True)
 assert fields['demag_postprocessing_complete']
 knee=read(W2/'materials/N38UH_120C.json')['linearity_boundary_1percent_Br_H_A_m']
 report.update(status='HOT_BOUNDARY_PREVIEW_COMPLETE',full_equivalent_torque_Nm=6*fields['torque_Nm'],minimum_H_parallel_A_m=fields['minimum_H_parallel_A_m'],
       linearity_boundary_H_A_m=knee,minimum_recoil_linearity_margin_A_m=fields['minimum_H_parallel_A_m']-knee,fields=fields,
       nominal_recoil_linearity_check_pass=fields['minimum_H_parallel_A_m']>=knee,project=str(project),
       scope='Finite saved-field minimum with sharp rectangular magnet corners; numerical risk screen, not irreversible-history or real-batch certification')
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'hot_boundary_preview.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('HOT_BOUNDARY_PREVIEW_COMPLETE',margin_A_m=report['minimum_recoil_linearity_margin_A_m'])
