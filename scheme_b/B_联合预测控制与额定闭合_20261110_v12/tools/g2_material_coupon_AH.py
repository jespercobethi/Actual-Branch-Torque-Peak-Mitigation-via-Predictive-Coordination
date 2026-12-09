"""Independent 1D imposed-flux PM constitutive check, before motor solves."""
from g2_common import *
import numpy as np,math,traceback,re
Maxwell2d=setup_aedt();guard_G1()
assert not (P2/'material_coupon_AH.json').exists()
write(D2/'material_coupon_AH_protocol.json',dict(utc=utc(),before_results=True,
  geometry='10mm width,5.5mm height uniform PM rectangle;1mm extrusion',
  boundary='Az(left)=0,Az(right)=-B*0.01m; top/bottom normal H symmetry',
  temperatures_C=[20,120],imposed_B_T=[0.,.4,.8],
  expected='H_parallel obtained independently by inverse interpolation of the original library normal B-H points',
  maximum_B_abs_error_T=1e-5,maximum_H_error='max(1000A/m,2%*abs(expectedH))',
  PM_axis='global +Y; negative coercivity magnitude as specified by the library',
  solver='Maxwell2D2024.2 Magnetostatic',maximum_seconds_per_solve=300))
report=dict(utc=utc(),status='RUNNING',points=[],projects=[]);app=None;started=time.monotonic()

def integral(app,name,quantity,component,setup,variation,dest):
 f=app.ofieldsreporter;f.CalcStack('clear');f.EnterQty(quantity);f.CalcOp(component);f.EnterSurf(name);f.CalcOp('Integrate')
 f.CalculatorWrite(str(dest),['Solution:=',setup+' : LastAdaptive'],variation)
 return float(dest.read_text(encoding='utf-8-sig').splitlines()[-1].strip())

def measure(app,setup,path):
 area=app.modeler['PMcoupon'].faces[0].area*1e-6
 variation=['AzRight:=',str(app['AzRight'])]
 B=integral(app,'PMcoupon','B','ScalarY',setup,variation,path.with_name(path.name+'_B.fld'))/area
 H=integral(app,'PMcoupon','H','ScalarY',setup,variation,path.with_name(path.name+'_H.fld'))/area
 return B,H

try:
 for T in [20,120]:
  record=read(W2/'materials'/f'N38AH_{T}C.json');name=f'MaterialCouponAH{T}C';folder=W2/'models'/name;folder.mkdir(exist_ok=False);project=folder/(name+'.aedt')
  app=Maxwell2d(project=str(project),design='Coupon',solution_type='Magnetostatic',version='2024.2',non_graphical=True,new_desktop=True)
  app.modeler.model_units='mm';vac=app.materials.add_material('vacuum');vac.permeability=1;vac.permittivity=1;vac.conductivity=0
  assert app.change_design_settings({'Background Material':'vacuum','ModelDepth':'1mm'})
  mat=app.materials.add_material(f'G2_N38AH_{T}C');mat.permeability=record['BH_points'];mat.mass_density=7500;mat.conductivity=1/(180e-8)
  assert mat.set_magnetic_coercivity(record['coercivity_magnitude_A_m'],0,1,0)
  body=app.modeler.create_polyline([[0,0,0],[10,0,0],[10,5.5,0],[0,5.5,0]],cover_surface=True,close_surface=True,name='PMcoupon',material=mat.name);assert body;body.solve_inside=True
  left=[e.id for e in body.edges if abs(e.midpoint[0])<1e-6];right=[e.id for e in body.edges if abs(e.midpoint[0]-10)<1e-6]
  normal=[e.id for e in body.edges if abs(e.midpoint[1])<1e-6 or abs(e.midpoint[1]-5.5)<1e-6]
  assert len(left)==len(right)==1 and len(normal)==2
  app['AzRight']='0';assert app.assign_vector_potential(left,0,'Left_Az0');assert app.assign_vector_potential(right,'AzRight','Right_Az');assert app.assign_symmetry(normal,'TopBottom_NormalH',is_odd=False)
  assert app.mesh.assign_length_mesh(['PMcoupon'],inside_selection=True,maximum_length='.5mm',maximum_elements=None,name='CouponMesh')
  for B in [0.,.4,.8]:
   name=f'B{int(B*1000):03d}';app['AzRight']=repr(-B*.01);setup=app.create_setup(name);setup.props['MaximumPasses']=10;setup.props['MinimumPasses']=2;setup.props['PercentError']=.05;assert setup.update()
   app.save_project();native=project.read_text(encoding='utf-8');assert f"Magnitude='{record['coercivity_magnitude_A_m']:g}A_per_meter'" in native or 'A_per_meter' in native
   assert app.validate_simple()==1
   progress('PM_CONSTITUTIVE_SOLVE',temperature_C=T,B_T=B)
   begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False)
   while app.desktop_class.are_there_simulations_running:
    if time.monotonic()-begin>300:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Coupon300s budget')
    time.sleep(2)
   actual_B,actual_H=measure(app,name,folder/name)
   table=np.asarray(record['BH_points']);expected_H=float(np.interp(B,table[:,1],table[:,0]))
   point=dict(temperature_C=T,imposed_B_T=B,actual_mean_B_T=actual_B,expected_H_A_m=expected_H,actual_mean_H_A_m=actual_H,
       B_abs_error_T=abs(actual_B-B),H_relative_error=abs(actual_H-expected_H)/max(abs(expected_H),1e5),
       B_pass=abs(actual_B-B)<=1e-5,H_pass=abs(actual_H-expected_H)<=max(1000,.02*abs(expected_H)),solve_elapsed_s=time.monotonic()-begin)
   report['points'].append(point);write(P2/'material_coupon_AH_partial.json',report);print(json.dumps(point),flush=True)
  app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;digest=sha(project)
  app=Maxwell2d(project=str(project),design='Coupon',version='2024.2',non_graphical=True,new_desktop=True)
  B2,H2=measure(app,'B800',folder/'reopened_B800');last=report['points'][-1]
  assert abs(B2-last['actual_mean_B_T'])<1e-8 and abs(H2-last['actual_mean_H_A_m'])<1e-4
  app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==digest
  report['projects'].append(dict(project=str(project),sha256=digest,reopened_fields_match=True))
 report.update(status='COUPON_COMPLETE',all_pass=all(p['B_pass'] and p['H_pass'] for p in report['points']))
except Exception as exc:
 report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:
  try:report['vendor_messages']=[str(x) for x in app.odesktop.GetMessages('','',0)];app.save_project()
  except Exception:pass
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as exc:report['close_error']=str(exc)
 report.update(elapsed_s=time.monotonic()-started,G1_unchanged=guard_G1());write(P2/'material_coupon_AH.json',report)
if not report.get('all_pass'):raise SystemExit(1)
progress('PM_CONSTITUTIVE_COUPON_PASS',points=len(report['points']))
