from pathlib import Path
import os,json,time
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
ROOT=Path(__file__).resolve().parents[1]
d=Desktop(version='2024.2',aedt_process_id=46460,port=49701,new_desktop=False,non_graphical=True,close_on_exit=False);assert d.odesktop.GetProcessID()==46460
p=d.odesktop.SetActiveProject('B4_rotating_loss');path=str(p.GetPath()).replace('\\','/').lower();assert path.rstrip('/')=='e:/b_remaining_optimization_20261109_v4/em/transient_losses_v4'
r=dict(action='VENDOR_CLEAN_STOP_FOR_VALIDATED_SERIAL_DISPATCH_REVISION',pid=46460,project_path=path,reason='Same model3ms serial asynchronous solve normally completed27s while two-rank blocking full case remains in initialization; retain partial case and switch dispatcher, not thresholds',force_process_kill=False,requested_unix=time.time())
(ROOT/'evidence/parallel_v4_clean_stop.json').write_text(json.dumps(r,indent=2),encoding='utf-8');r['vendor_stop']=str(d.stop_simulations(clean_stop=True));p.Save();r['desktop_closed']=d.close_desktop()
(ROOT/'evidence/parallel_v4_clean_stop.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(json.dumps(r,indent=2))
