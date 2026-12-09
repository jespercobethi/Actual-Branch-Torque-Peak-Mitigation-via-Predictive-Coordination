from g2_common import *
import math,numpy as np,traceback
assert read(P2/'grid_export_probe_v2.json')['status'].startswith('PASS')
points=read(P2/'AH_static_partial.json')['points'];reference=next(p for p in points if p['temperature_C']==20 and p['mesh_level']==3 and p['point']=='Q80')
project=Path(reference['project']);digest=sha(project);app=None;rows=[];report=dict(utc=utc(),status='RUNNING')
write(D2/'independent_stress_protocol.json',dict(utc=utc(),before_stress_results=True,
 equation='Tz = stack_length*r^2/mu0 * integral(Br*Btheta,dtheta),air contour',
 radial_positions_mm=[104.25,104.5,104.75],angular_intervals=[360,720],sector_multiplier=6,
 comparison='Native rotor torque versus independently coded airgap stress quadrature',relative_target=.05,
 numerical_scope='Independent postprocessing method, not an independent physical experiment or a second FEM solver'))
try:
 app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=True)
 variations={'I_'+ph:f'{reference["phase_currents_A"][ph]:.16g}A' for ph in 'ABC'}
 for radius in [104.25,104.5,104.75]:
  for n in [360,720]:
   path=W2/'raw'/f'stress_r{str(radius).replace(".","p")}_N{n}.fld'
   result=app.post.export_field_file_on_grid(quantity='B',solution=reference['setup']+' : LastAdaptive',variations=variations,
      file_name=str(path),grid_type='Cylindrical',grid_center=[0,0,0],grid_start=[radius,0,0],grid_stop=[radius,60,0],
      grid_step=[0,60/n,0],is_vector=True,reference_coordinate_system='Global',export_with_sample_points=True,export_in_si_system=True,export_field_in_reference=True)
   assert result and path.exists();data=[]
   for line in path.read_text(encoding='utf-8-sig').splitlines():
    try:v=[float(x) for x in line.split()]
    except ValueError:continue
    if len(v)==6:data.append(v)
   a=np.asarray(data);assert len(a)==n+1 and np.isfinite(a).all()
   theta=a[:,1];Br=a[:,3]*np.cos(theta)+a[:,4]*np.sin(theta);Bt=-a[:,3]*np.sin(theta)+a[:,4]*np.cos(theta)
   torque=6*.18*(radius*.001)**2/(4e-7*np.pi)*np.trapezoid(Br*Bt,theta)
   error=abs(torque-reference['torque_Nm'])/abs(reference['torque_Nm'])
   rows.append(dict(radius_mm=radius,intervals=n,stress_torque_Nm=float(torque),native_torque_Nm=reference['torque_Nm'],relative_error=float(error),passed=bool(error<=.05),field_file=str(path),sha256=sha(path)))
   progress('INDEPENDENT_STRESS_QUADRATURE',radius_mm=radius,intervals=n,torque_Nm=float(torque),relative_error=float(error))
 report.update(status='STRESS_QUADRATURE_COMPLETE',all_pass=all(p['passed'] for p in rows),rows=rows,
   maximum_relative_error=max(p['relative_error'] for p in rows),
   radial_relative_spread=(max(p['stress_torque_Nm'] for p in rows if p['intervals']==720)-min(p['stress_torque_Nm'] for p in rows if p['intervals']==720))/abs(reference['torque_Nm']))
except Exception as exc:report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc(),rows=rows)
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(source_project_unchanged=sha(project)==digest,G1_unchanged=guard_G1());write(P2/'independent_stress.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
progress('INDEPENDENT_STRESS_COMPLETE',all_pass=report['all_pass'])
