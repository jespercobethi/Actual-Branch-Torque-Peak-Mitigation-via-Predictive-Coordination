"""Two new spatial levels for original differential-current stencil.

Fine level retained from frozen17point map. Perturbations around80A are
derivative probes, not additional accepted continuous operating points.
"""
from pathlib import Path
import sys,os,time,re,shutil,math,traceback,ast,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from common import *
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
sys.path.insert(0,str(PREV/'em'));from motor_geometry import build_geometry
geom=build_geometry(read(PREV/'config/conditional_motor_library_v2.json'));old=read(OLD/'em/dq_map_receipt.json');ed=np.asarray(old['axes']['d']);eq=np.array([-ed[1],ed[0]])
reference=read(ROOT/'reports/magnet_coordinate_preflight.json');source=Path(reference['source']);digest=sha(source);assert digest==reference['source_sha256']
helpers=ROOT/'em/validate_local_angle_maxwell.py';helpertext=helpers.read_text(encoding='utf-8');lines=helpertext.splitlines();tree=ast.parse(helpertext)
for node in tree.body:
 if isinstance(node,ast.FunctionDef) and node.name in ['field_flux','torque','native_vectors']:exec('\n'.join(lines[node.lineno-1:node.end_lineno]),globals())
spec=dict(utc=utc(),before_new_mesh_outcomes=True,steel_airgap_mesh_mm=[[5,.5],[3,.33],[2,.2]],new_stencils=[[-1,80],[1,80],[0,79],[0,81]],fine_level_from_frozen_map=True,finite_difference_step_A=1,perturbation_scope='Numerical differential probes, including81A, not continuous-current rating',last_L_Frobenius_relative_max=.03,each_energy_percent_max=.5,max_passes=12,per_point_s=900,helpers_sha256=sha(helpers),fine_receipt_sha256=sha(OLD/'em/dq_map_receipt.json'),original_source_sha256=digest)
write(ROOT/'config/incremental_mesh_protocol_v2.json',spec);folder=WORK/'em/incremental_mesh_v2';folder.mkdir(exist_ok=False);started=time.monotonic();app=None;report=dict(status='RUNNING',points=[],levels=[])
try:
 for level,(steel,gap) in enumerate(spec['steel_airgap_mesh_mm'][:2],1):
  current=[]
  for index,(id_,iq) in enumerate(spec['new_stencils']):
   name=f'InductanceL{level}P{index}';pointdir=folder/name;pointdir.mkdir();project=pointdir/(name+'.aedt');shutil.copy2(source,project)
   app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);assert len(app.modeler.object_names)==88
   mesh={q.name:q for q in app.mesh.meshoperations};mesh['MotorLength'].props['MaxLength']=str(steel)+'mm';mesh['MotorLength'].update();mesh['AirgapLength'].props['MaxLength']=str(gap)+'mm';mesh['AirgapLength'].update()
   ab=id_*ed+iq*eq;currents=dict(zip('ABC',[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]))
   for ph,v in currents.items():app['I_'+ph]=f'{v:.16g}A'
   areas={g['name']:app.modeler[g['name']].faces[0].area*1e-6 for g in geom['coils']};setup=app.create_setup(name);setup.props['MaximumPasses']=12;setup.props['MinimumPasses']=2;setup.props['PercentError']=.5;assert setup.update();app.save_project();assert app.validate_simple()==1
   native=project.read_text(encoding='utf-8')
   for mesh_name,expected in [('MotorLength',steel),('AirgapLength',gap)]:
    block=re.search(r"\$begin\s+'"+mesh_name+r"'(.+?)\$end\s+'"+mesh_name+r"'",native,re.S);assert block
    value=re.search(r"MaxLength='([^']+)'",block.group(1)).group(1);assert value.endswith('mm') and abs(float(value[:-2])-expected)<1e-12
   vectors=native_vectors(project)
   for v,m in zip(vectors,reference['magnets']):assert abs(v['magnitude_A_m']-m['magnitude_A_m'])<1e-6 and abs(np.asarray(v['direction'])-m['global_direction']).max()<1e-10
   begin=time.monotonic();assert app.analyze_setup(name,cores=1,tasks=1,blocking=False);time.sleep(2)
   while app.desktop_class.are_there_simulations_running:
    if time.monotonic()-begin>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('900s solver lease')
    write(ROOT/'evidence/incremental_mesh_progress_v2.json',dict(stage=name,completed=len(report['points']),planned=8,point_s=time.monotonic()-begin,total_s=time.monotonic()-started));time.sleep(3)
   conv=ROOT/'em'/(name+'_convergence.txt');app.export_convergence(name,output_file=str(conv));match=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',conv.read_text(encoding='utf-8',errors='replace'));assert match and all(float(v.strip())<=.5 for v in match.groups())
   lam,raw=field_flux(app,name,areas,pointdir,'solved',ed);T=torque(app,name);app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None;project_hash=sha(project)
   app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True);reopened,raw2=field_flux(app,name,areas,pointdir,'reopened',ed);Tr=torque(app,name);assert abs(reopened-lam).max()<1e-7 and abs(Tr-T)<.001;app.release_desktop(close_projects=True,close_desktop=True);app=None;assert sha(project)==project_hash
   row=dict(level=level,steel_mm=steel,gap_mm=gap,id_A=id_,iq_A=iq,lambda_Wb=lam.tolist(),torque_Nm=T,energy_converged=True,native_reopen_pass=True,project=str(project),project_sha256=project_hash,raw_coil_integrals=raw);current.append(row);report['points'].append(row);write(ROOT/'em/incremental_mesh_partial_v2.json',report);print('INDUCTANCE_MESH_POINT '+name,flush=True)
  lookup={(v['id_A'],v['iq_A']):np.asarray(v['lambda_Wb']) for v in current};L=np.column_stack([(lookup[1,80]-lookup[-1,80])/2,(lookup[0,81]-lookup[0,79])/2]);report['levels'].append(dict(level=level,steel_mm=steel,gap_mm=gap,incremental_dq_H=L.tolist(),minimum_symmetric_eigenvalue_H=float(np.linalg.eigvalsh((L+L.T)/2).min())))
 fine=np.asarray(old['incremental_dq_H']['1']);report['levels'].append(dict(level=3,steel_mm=2,gap_mm=.2,incremental_dq_H=fine.tolist(),source=str(OLD/'em/dq_map_receipt.json'),source_sha256=spec['fine_receipt_sha256'],minimum_symmetric_eigenvalue_H=float(np.linalg.eigvalsh((fine+fine.T)/2).min())))
 medium=np.asarray(report['levels'][1]['incremental_dq_H']);change=float(np.linalg.norm(medium-fine)/np.linalg.norm(fine));entry=np.abs(medium-fine)/np.maximum(abs(fine),1e-12)
 report.update(status='COMPLETE_THREE_SPATIAL_LEVEL_INCREMENTAL_MATRIX_CHECK',last_matrix_relative_change=change,last_entry_relative_changes=entry.tolist(),matrix_mesh_gate_pass=change<=.03,all_matrices_positive_definite=all(v['minimum_symmetric_eigenvalue_H']>0 for v in report['levels']))
except Exception as e:report.update(status='FAILED_OR_PARTIAL',error=str(e),traceback=traceback.format_exc())
finally:
 if app:
  try:app.release_desktop(close_projects=True,close_desktop=True)
  except Exception as e:report['close_error']=str(e)
 report.update(elapsed_s=time.monotonic()-started,source_unchanged=sha(source)==digest,protocol_sha256=sha(ROOT/'config/incremental_mesh_protocol_v2.json'));write(ROOT/'em/incremental_mesh_receipt_v2.json',report)
if report['status']=='FAILED_OR_PARTIAL':raise SystemExit(1)
