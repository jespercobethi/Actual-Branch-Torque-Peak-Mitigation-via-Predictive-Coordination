"""Compare to the static source topology, not a transient model's band count."""
from pathlib import Path
import sys,os,shutil,math,numpy as np,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
r=read(ROOT/'em/br_sensitivity_receipt_v2.json');assert r['status']=='COMPLETE_CONDITIONAL_BR_SENSITIVITY_SOLVES'
assert read(ROOT/'evidence/br_sensitivity_v2_process.json')['actual_exit_code']==0
source=Path('E:/B_remaining_optimization_20261109_v4/em/dq_map/B4_DQ_map.aedt');assert sha(source)==r['plan']['source_sha256']
folder=WORK/'em/static_geometry_reference_readback';folder.mkdir(exist_ok=False);clone=folder/'StaticGeometrySource.aedt';shutil.copy2(source,clone);assert sha(clone)==r['plan']['source_sha256']
app=None
try:
 app=Maxwell2d(project=str(clone),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);source_names=sorted(app.modeler.object_names)
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
project=Path(r['project']);before=sha(project);geometry=build_geometry(read(PREV/'config/conditional_motor_library_v2.json'));currents=np.array(list(r['actual_phase_current_A'].values()))
assert abs(currents.sum())<1e-8 and abs(np.sqrt(2/3*np.sum(currents**2))-80)<1e-8
points=[];app=None
try:
 app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);names=sorted(app.modeler.object_names);assert names==source_names
 assert len(geometry['coils'])==72 and all(coil['name'] in names for coil in geometry['coils'])
 assert len([name for name in names if name.startswith('PM')])==12
 for p in r['points']:
  q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=p['setup']+' : LastAdaptive');_,v=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True);torque=float(np.ravel(v)[0]);assert abs(torque-p['torque_Nm'])<.001,(p['setup'],torque,p['torque_Nm'])
  points.append(dict(setup=p['setup'],Br_multiplier=p['Br_multiplier'],native_reopened_torque_Nm=torque,maximum_difference_Nm=abs(torque-p['torque_Nm'])))
finally:
 if app:app.release_desktop(close_projects=True,close_desktop=True)
assert sha(project)==before and sha(source)==r['plan']['source_sha256']
text=project.read_text(encoding='utf-8');mags=[float(v[:-len('A_per_meter')]) for v in re.findall(r"Magnitude='([^']+A_per_meter)'",text)];assert len(mags)==12 and all(-8e5<v<-7e5 for v in mags)
write(ROOT/'reports/br_v2_independent_native_readback.json',dict(status='PASS_STATIC_SOURCE_TOPOLOGY_72COILS_12PM_THREE_REOPENED_SOLUTIONS',utc=utc(),points=points,object_count=len(names),reference_static_object_count=len(source_names),object_names_match_static_source=True,coil_sides=72,magnets=12,final_active_Br_multiplier=.85,final_native_coercivity_A_m=mags,project_sha256=before,project_unchanged_by_readback=True,source_project_unchanged=True,source_project_sha256=sha(source),Br_temperature_mapping_verified=False,real_rating_verified=False,
 first_readback_failure='An incorrect89-object expectation from the rotating transient model was applied to a magnetostatic model. The corrected gate compares the complete object-name set to a byte-identical copy of the original static source; no geometry was changed.',
 reproduction_note='Final project active material is0.85Br. The driver restores its multiplier before each named point; setup names alone are not saved parameter variations.'))
print('STATIC_SOURCE_MATCHED_NATIVE_READBACK_PASS objects='+str(len(names)),flush=True)
