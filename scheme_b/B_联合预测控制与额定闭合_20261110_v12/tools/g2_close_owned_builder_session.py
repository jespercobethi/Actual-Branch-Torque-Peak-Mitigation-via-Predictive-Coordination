from g2_common import *
import re
log=(ROOT/'logs/g2_static_study.log').read_text(encoding='utf-8',errors='replace')
pid=int(re.search(r'process ID (\d+)',log).group(1));port=int(re.search(r'gRPC port (\d+)',log).group(1))
project=W2/'models/Static20C/Static20C.aedt';Maxwell2d=setup_aedt()
app=Maxwell2d(project=str(project),design='H36P6_G2',version='2024.2',non_graphical=True,new_desktop=False,aedt_process_id=pid,port=port)
messages=[str(v) for v in app.odesktop.GetMessages('','',0)]
write(P2/'builder_validation_failure_diagnosis.json',dict(utc=utc(),owned_pid=pid,owned_port=port,project=str(project),
      setup_names=app.setup_names,vendor_messages=messages,reason='Builder called validate before creating any solve setup; physics has not yet been solved',G1_unchanged=guard_G1()))
app.save_project();app.release_desktop(close_projects=True,close_desktop=True)
progress('OWNED_FAILED_BUILDER_SESSION_CLOSED',owned_pid=pid)
