from pathlib import Path
import os,json,hashlib,shutil
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
root=Path(__file__).resolve().parents[1];project=Path('E:/B_remaining_optimization_20261109_v4/em/transient_v7_BE_refinement/B4_rotating_loss.aedt')
backup=root/'evidence/v7_project_before_idle_close.aedt';assert not backup.exists();shutil.copy2(project,backup);before=hashlib.sha256(project.read_bytes()).hexdigest()
d=Desktop(version='2024.2',aedt_process_id=51516,port=51727,new_desktop=False,non_graphical=True,close_on_exit=False)
assert d.odesktop.GetProcessID()==51516 and not d.are_there_simulations_running and list(d.odesktop.GetProjectList())==['B4_rotating_loss']
p=d.odesktop.SetActiveProject('B4_rotating_loss');path=str(p.GetPath()).replace('\\','/').lower().rstrip('/');assert path=='e:/b_remaining_optimization_20261109_v4/em/transient_v7_be_refinement'
closed=d.close_desktop();after=hashlib.sha256(project.read_bytes()).hexdigest();result=dict(action='NATIVE_CLOSE_IDENTIFIED_OWNED_IDLE_V7_ONLY',pid=51516,project_path=path,closed=closed,save_requested=False,force_kill=False,sha256_before=before,sha256_after=after,project_file_unchanged=before==after)
(root/'evidence/owned_idle_v7_closed.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
