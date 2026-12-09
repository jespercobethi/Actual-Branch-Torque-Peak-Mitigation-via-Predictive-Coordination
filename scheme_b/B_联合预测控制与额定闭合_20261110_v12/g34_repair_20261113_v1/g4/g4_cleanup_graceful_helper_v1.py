"""Bounded externally: attach only owned Desktop58755, capture messages/save/close."""
import json
from pathlib import Path
import os
import time
from ansys.aedt.core.generic.settings import settings
settings.enable_error_handler=False
settings.enable_global_log_file=False
settings.enable_local_log_file=False
from ansys.aedt.core import Desktop
folder=Path('E:/B_G34_20261113_v1/g4/recovery_20261113_1838_v1')
assert folder.is_dir()
def event(stage,**kw):
    with (folder/'graceful_events.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(dict(stage=stage,monotonic=time.monotonic(),**kw))+'\n')
event('ATTACH_START',pid=79532,port=58755)
d=Desktop(version='2024.2',new_desktop=False,non_graphical=True,port=58755,aedt_process_id=79532,close_on_exit=False)
event('ATTACHED')
messages=[str(x) for x in d.odesktop.GetMessages('','',0)]
(folder/'native_messages_before_close.json').write_text(json.dumps(messages,ensure_ascii=False,indent=2),encoding='utf-8')
names=list(d.odesktop.GetProjectList());event('PROJECTS',names=names)
assert names==['g4_ref_T120_map_v1'],names
d.stop_simulations(clean_stop=True);event('STOP_REQUESTED')
p=d.odesktop.SetActiveProject(names[0]);p.Save();event('SAVED')
d.release_desktop(close_projects=True,close_desktop=True);event('CLOSED')
