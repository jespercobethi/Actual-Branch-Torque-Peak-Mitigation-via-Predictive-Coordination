"""Close only our identified, unsolved12:06 failed desktop; preserve its file."""
from pathlib import Path
import os,json,hashlib,shutil
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
root=Path(__file__).resolve().parents[1]
project=Path('E:/B_remaining_optimization_20261109_v4/em/transient_losses/B4_rotating_loss.aedt')
receipt=dict(pid=49780,port=59461,claimed_ownership_log='logs/rotating_loss.log',action='PENDING_NATIVE_OWNED_IDLE_CLOSE')
backup=root/'evidence/failed_v1_project_before_idle_close.aedt';assert not backup.exists();shutil.copy2(project,backup)
receipt['project_sha256_before']=hashlib.sha256(project.read_bytes()).hexdigest()
d=Desktop(version='2024.2',aedt_process_id=49780,port=59461,new_desktop=False,non_graphical=True,close_on_exit=False)
assert d.odesktop.GetProcessID()==49780 and not d.are_there_simulations_running
assert list(d.odesktop.GetProjectList())==['B4_rotating_loss']
p=d.odesktop.SetActiveProject('B4_rotating_loss');actual=str(p.GetPath()).replace('\\','/').lower().rstrip('/')
assert actual=='e:/b_remaining_optimization_20261109_v4/em/transient_losses',actual
receipt.update(project_path=actual,backup=str(backup),force_kill=False,save_requested=False,closed=d.close_desktop())
receipt['project_sha256_after']=hashlib.sha256(project.read_bytes()).hexdigest()
receipt['project_file_unchanged']=receipt['project_sha256_before']==receipt['project_sha256_after']
receipt['action']='NATIVE_CLOSE_OWNED_IDLE_FAILED_V1_ONLY'
(root/'evidence/owned_idle_failed_v1_closed.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print(json.dumps(receipt,indent=2))
