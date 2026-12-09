from g2_common import *
import numpy as np
path=W2/'raw/coupon_B_cylindrical.fld';rows=[]
for line in path.read_text(encoding='utf-8-sig').splitlines():
 try:v=[float(x) for x in line.split()]
 except ValueError:continue
 if len(v)==6:rows.append(v)
a=np.asarray(rows);assert len(a)==721
assert abs(a[:,0]-.001).max()<1e-12 and abs(a[0,1])<1e-12 and abs(a[-1,1]-2*np.pi)<1e-12
assert np.max(abs(a[:,4]-.8))<.008 and np.max(abs(a[:,3]))<.008
write(P2/'grid_export_probe_v2.json',dict(utc=utc(),status='PASS_CYLINDRICAL_SAMPLE_COORDINATES_AND_GLOBAL_VECTOR',
  coordinate_columns=['rho_m','phi_rad','z_m'],field_columns=['Bx_global_T','By_global_T','Bz_global_T'],
  sample_points=len(a),maximum_By_difference_T=float(abs(a[:,4]-.8).max()),
  original_error='Caller treated explicitly labelled cylindrical sample coordinates as Cartesian; native field vector remains inGlobal frame',
  no_field_solve_repeated=True,field_sha256=sha(path),G1_unchanged=guard_G1()))
progress('FIELD_GRID_COORDINATES_CORRECTED',samples=len(a))
