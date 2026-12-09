from g2_common import *
from g2_native_builder_AH import make_static,build_geometry,derive
from g2_sector_builder_AH import make_sector
from g2_field_utils_v2 import current_frame,extract_static
import numpy as np,traceback
assert read(P2/'material_coupon_AH.json')['all_pass'];config=read(D2/'motor_definition_v2_AH.json');geometry=build_geometry(config)
write(D2/'geometry_AH.json',geometry);write(D2/'geometric_export_AH.json',derive(config,geometry))
report=dict(utc=utc(),status='RUNNING',points=[]);app=None;axis=None
try:
 for kind in ['Full','Sector']:
  folder=W2/'models'/f'AHAnchor{kind}';folder.mkdir(exist_ok=False);project=folder/f'AHAnchor{kind}.aedt'
  if kind=='Full':app,model=make_static(project,20);geom=geometry
  else:app,geom,model=make_sector(project,20)
  for name,I in [('OC',0.),('Q80',80.)]:
   current_frame(app,0,I,axis if axis is not None else [1.,0.]);setup=app.create_setup(name);setup.props['MaximumPasses']=16;setup.props['MinimumPasses']=2;setup.props['PercentError']=.1;setup.update();assert app.validate_simple()==1;app.save_project()
   begin=time.monotonic();assert app.analyze_setup(name,cores=4,tasks=1,blocking=False);time.sleep(2)
   while app.desktop_class.are_there_simulations_running:
    if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('AHanchor900s')
    progress('AH_ANCHOR_SOLVING',model=kind,point=name,elapsed_s=time.monotonic()-begin);time.sleep(5)
   fields=extract_static(app,name,folder,axis if axis is not None else [1.,0.],geom,config,with_demag=True)
   if axis is None:
    v=np.asarray(fields['flux_alpha_beta_Wb']);axis=(v/np.linalg.norm(v)).tolist();fields['lambda_dq_Wb']=[float(np.linalg.norm(v)),0.]
    write(D2/'frozen_dq_axis_AH.json',dict(utc=utc(),axis_d=axis,source=str(project),setup=name,policy='Frozen fromAHcoldOC before anyAHloaded point'))
   factor=1 if kind=='Full' else 6
   point=dict(model=kind,point=name,torque_full_equivalent_Nm=factor*fields['torque_Nm'],flux_alpha_beta_full_equivalent_Wb=(factor*np.asarray(fields['flux_alpha_beta_Wb'])).tolist(),
       fields=fields,project=str(project),solve_elapsed_s=time.monotonic()-begin)
   report['points'].append(point);write(P2/'AH_anchor_partial.json',report)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None
 checks=[]
 for name in ['OC','Q80']:
  a=next(p for p in report['points'] if p['model']=='Full' and p['point']==name);b=next(p for p in report['points'] if p['model']=='Sector' and p['point']==name)
  ferr=np.linalg.norm(np.asarray(a['flux_alpha_beta_full_equivalent_Wb'])-b['flux_alpha_beta_full_equivalent_Wb'])/np.linalg.norm(a['flux_alpha_beta_full_equivalent_Wb'])
  diff=abs(a['torque_full_equivalent_Nm']-b['torque_full_equivalent_Nm']);checks.append(dict(point=name,flux_relative_error=float(ferr),torque_difference_Nm=diff,passed=bool(ferr<=.02 and diff<=max(.5,.02*abs(a['torque_full_equivalent_Nm'])))))
 report.update(status='AH_FULL_SECTOR_ANCHOR_COMPLETE',checks=checks,all_pass=all(p['passed'] for p in checks))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:app.save_project()
  except Exception:pass
  app.release_desktop(close_projects=True,close_desktop=True)
 report.update(G1_unchanged=guard_G1());write(P2/'AH_anchor.json',report)
if not report.get('all_pass'):raise SystemExit(1)
progress('AH_FULL_SECTOR_ANCHOR_PASS')
