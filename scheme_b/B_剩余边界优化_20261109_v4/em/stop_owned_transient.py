"""Request vendor clean-stop of only the owned expensive motion-band probe."""
from pathlib import Path
import os,json,time
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
ROOT=Path(__file__).resolve().parents[1]
desktop=Desktop(version='2024.2',aedt_process_id=51224,new_desktop=False,non_graphical=True,close_on_exit=False)
pid=desktop.odesktop.GetProcessID();projects=list(desktop.odesktop.GetProjectList());assert pid==51224 and projects==['B4_rotating_loss'],(pid,projects)
receipt=dict(action='VENDOR_CLEAN_STOP_NOT_PROCESS_KILL',pid=pid,projects=projects,reason='Full-motion interface1800segments exceeded initial resource estimate without completing the first probe; retain partial field data and use numerically checked600/1200segment study',requested_unix=time.time(),physics_thresholds_relaxed=False)
(ROOT/'evidence/transient_clean_stop_request.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
receipt['vendor_result']=str(desktop.stop_simulations(clean_stop=True))
(ROOT/'evidence/transient_clean_stop_request.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print(json.dumps(receipt,indent=2))
