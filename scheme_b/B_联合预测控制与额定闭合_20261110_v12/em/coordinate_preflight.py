from pathlib import Path
import sys,os,re,shutil,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
source=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map/B4_DQ_map.aedt');digest=sha(source);folder=WORK/'em/coordinate_preflight';folder.mkdir(exist_ok=False);project=folder/'CoordinateReference.aedt';shutil.copy2(source,project)
def material_vector(name):
 text=project.read_text(encoding='utf-8');block=re.search(r"\$begin\s+'"+re.escape(name)+r"'(.+?)\$end\s+'"+re.escape(name)+r"'",text,re.S|re.I);assert block
 magnitude=re.search(r"Magnitude='([^']+)'",block.group(1)).group(1);assert magnitude.endswith('A_per_meter');v=[float(magnitude[:-len('A_per_meter')])]
 v.extend(float(re.search(r"DirComp"+str(k)+r"='([^']+)'",block.group(1)).group(1)) for k in [1,2,3]);return v
app=None;rows=[]
try:
 app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);systems={s.name:s for s in app.modeler.coordinate_systems}
 def global_rotation(name,seen=()):
  if name=='Global':return np.eye(3)
  assert name not in seen;cs=systems[name];R=np.asarray(cs.quaternion.to_rotation_matrix(),dtype=float);parent=cs.ref_cs or 'Global';return global_rotation(parent,seen+(name,))@R
 for obj in [n for n in app.modeler.object_names if n.startswith('PM')]:
  material=app.modeler[obj].material_name;cs=app.modeler[obj].part_coordinate_system;local=material_vector(material);R=global_rotation(cs);assert abs(R.T@R-np.eye(3)).max()<1e-9
  direction=R@np.asarray(local[1:]);assert abs(np.linalg.norm(direction)-1)<1e-8
  rows.append(dict(object=obj,material=material,part_cs=cs,magnitude_A_m=local[0],local_direction=local[1:],global_direction=direction.tolist(),global_rotation=R.tolist()))
 assert len(rows)==12 and len(app.modeler.object_names)==88
 names=app.modeler.object_names
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
assert sha(source)==digest
write(ROOT/'reports/magnet_coordinate_preflight.json',dict(status='PASS_NATIVE_SIGNED_MAGNET_VECTORS_TO_GLOBAL_FRAME',utc=utc(),source=str(source),source_sha256=digest,source_unchanged=True,objects=names,magnets=rows,no_field_solve=True))
print('MAGNET_COORDINATE_PREFLIGHT_PASS',flush=True)
