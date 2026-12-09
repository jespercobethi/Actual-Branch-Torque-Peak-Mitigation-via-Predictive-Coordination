from g2_common import *
import numpy as np,traceback
project=W2/'models/MaterialCoupon20C/MaterialCoupon20C.aedt';digest=sha(project);app=None;report=dict(utc=utc(),status='RUNNING')
try:
 app=setup_aedt()(project=str(project),design='Coupon',version='2024.2',non_graphical=True,new_desktop=True)
 path=W2/'raw/coupon_B_cylindrical.fld'
 result=app.post.export_field_file_on_grid(quantity='B',solution='B800 : LastAdaptive',variations={'AzRight':'-0.008'},file_name=str(path),
     grid_type='Cylindrical',grid_center=[5,2.75,0],grid_start=[1,0,0],grid_stop=[1,360,0],grid_step=[0,.5,0],
     is_vector=True,export_with_sample_points=True,reference_coordinate_system='Global',export_in_si_system=True,export_field_in_reference=True)
 assert result and path.is_file();rows=[]
 for line in path.read_text(encoding='utf-8-sig').splitlines():
  try:values=[float(v) for v in line.split()]
  except ValueError:continue
  if len(values)==6:rows.append(values)
 a=np.asarray(rows);assert len(a)>=720
 assert abs(np.hypot(a[:,0]-.005,a[:,1]-.00275)-.001).max()<1e-7
 assert np.max(abs(a[:,4]-.8))<.008 and np.max(abs(a[:,3]))<.008
 report.update(status='PASS_CYLINDRICAL_GRID_GLOBAL_VECTOR_AND_SI_COORDINATES',sample_points=len(a),
       maximum_By_difference_T=float(abs(a[:,4]-.8).max()),maximum_Bx_T=float(abs(a[:,3]).max()),field_file=str(path),field_sha256=sha(path))
except Exception as exc:report.update(status='FAIL',error=str(exc),traceback=traceback.format_exc())
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
 report.update(source_project_unchanged=sha(project)==digest,G1_unchanged=guard_G1());write(P2/'grid_export_probe.json',report)
assert report['status'].startswith('PASS') and report['source_project_unchanged']
progress('FIELD_GRID_EXPORT_VERIFIED',sample_points=report['sample_points'])
