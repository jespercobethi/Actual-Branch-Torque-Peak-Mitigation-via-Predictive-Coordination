from pathlib import Path
import os,json
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
ROOT=Path(__file__).resolve().parents[1]
d=Desktop(version='2024.2',aedt_process_id=51224,port=50893,new_desktop=False,non_graphical=True,close_on_exit=False)
assert d.odesktop.GetProcessID()==51224
p=d.odesktop.SetActiveProject('B4_rotating_loss');path=str(p.GetPath()).replace('\\','/').lower()
assert path.rstrip('/')=='e:/b_remaining_optimization_20261109_v4/em/transient_losses_v3',path
p.Save();r=dict(action='OFFICIAL_CLOSE_OWNED_ALREADY_STOPPED_DESKTOP',pid=51224,project_path=path,running_v4_untouched=True,force_process_kill=False)
r['closed']=d.close_desktop();(ROOT/'evidence/owned_stopped_desktop_closed.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))
