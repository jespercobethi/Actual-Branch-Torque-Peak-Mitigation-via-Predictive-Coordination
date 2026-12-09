"""Production replay with explicit vendor MEX API version metadata.

Controller equations, raw tasks and monitor margins stay frozen.
"""
from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1];folder=root/'src/+gmonver';folder.mkdir(exist_ok=False)
for name in ['run_fresh.m','run_windows.m','simulate.m']:
    text=(root/'src/+gmonnoclr'/name).read_text(encoding='utf-8')
    text=text.replace('fresh_monitor_noclr','fresh_monitor_versioned').replace('evidence/noclr','evidence/versioned')
    text=text.replace('gmonnoclr.simulate','gmonver.simulate').replace('gmonnoclr.run_windows','gmonver.run_windows')
    text=text.replace('gmon.step_frame','gmonver.step_frame').replace('g1_handoff_current_mex','frozen_versioned_current')
    if name=='run_fresh.m':text=text.replace("addpath(fullfile(root,'native/bin'));","addpath(fullfile(root,'native/bin/versioned'));")
    (folder/name).write_text(text,encoding='utf-8')
step=(root/'src/+gmon/step_frame.m').read_text(encoding='utf-8').replace('g1switch.step_frame','gmonver.actor_frame').replace('b4_monitor_mex','frozen_versioned_monitor')
(folder/'step_frame.m').write_text(step,encoding='utf-8')
(folder/'actor_frame.m').write_text("function [iq,s,d]=actor_frame(frame,ref,reported,c,s)\n[iq,s,d]=frozen_versioned_actor(frame(c.sensor_order),ref,double(reported(:)),c.params,c.model,s);\nend\n",encoding='utf-8')
entry=(root/'tools/noclr_producer_entry.m').read_text(encoding='utf-8').replace('gmonnoclr.run_fresh','gmonver.run_fresh').replace('noclr_','versioned_').replace('gmonnoclr:audit','gmonver:audit').replace('NOCLR_PRODUCER','VERSIONED_PRODUCER')
(root/'tools/versioned_producer_entry.m').write_text(entry,encoding='utf-8')
audit=(root/'tools/audit_no_clr_producer.py').read_text(encoding='utf-8').replace('noclr_','versioned_').replace('fresh_monitor_noclr','fresh_monitor_versioned').replace('NOCLR_AUDIT','VERSIONED_AUDIT')
# Count verified updates rather than deriving that count from a presumed length.
audit=audit.replace('checks=metrics=windows=window_checks=csvs=0','checks=metrics=windows=window_checks=csvs=updates=0')
audit=audit.replace("        for am,bm in zip(a['r']['motion'],b['r']['motion']):", "        assert len(a['r']['motion'])==len(b['r']['motion'])==6000\n        for am,bm in zip(a['r']['motion'],b['r']['motion']):\n            updates+=1")
audit=audit.replace('exact_controller_monitor_updates=56*6000','exact_controller_monitor_updates=updates')
(root/'tools/audit_versioned_producer.py').write_text(audit,encoding='utf-8')
runner=(root/'tools/run_no_clr_producer.ps1').read_text(encoding='utf-8').replace('noclr_','versioned_').replace('audit_no_clr_producer.py','audit_versioned_producer.py').replace('B4_NoCLR_','B4_Versioned_').replace('NoCLR producer','Versioned producer')
(root/'tools/run_versioned_producer.ps1').write_text(runner,encoding='utf-8')
protocol=dict(status='SOURCE_AND_NATIVE_API_BUILD_FROZEN_BEFORE_FULL_REPLAY',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    change='Unmodified equation sources rebuilt with installed R2021b c_mexapi_version.c, explicitR2017b separate-complex64bit API and matching MinGW import libraries',
    old_module_export_names=['mexFunction'],new_module_export_names=['mexFunction','mexfilerequiredapiversion'],compiler='PinnedZig0.13, still not a MathWorks-supportedcompiler',
    compatible_compiler_download_attempt='OfficialMathWorks-linkedMinGW6.3 SourceForgepublicmirrors returnedHTTP403; preserved',
    single_trace_preflight=dict(outer=6000,current=60000,all_numeric_max_differences=0,actual_natural_exit=0),
    root_cause_component_proven=False,mathematical_change=False,new_statistical_units=0,required_tasks=56,required_windows=2808,required_actual_exit=0,
    original_producer_failures_reclassified=False)
(root/'config/versioned_producer_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
shared=json.loads((root/'evidence/noclr_source_freeze.json').read_text(encoding='utf-8'))['files']
for f in shared:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256']
paths=[p for p in folder.glob('*.m')]+[root/'tools'/n for n in ['versioned_producer_entry.m','audit_versioned_producer.py','run_versioned_producer.ps1']]+list((root/'native/bin/versioned').glob('*.mexw64'))+[root/'config/versioned_producer_protocol.json']
rows=shared+[dict(path=str(p.relative_to(root)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
(root/'evidence/versioned_source_freeze.json').write_text(json.dumps(dict(status='FROZEN_BEFORE_VERSIONED_FULL_PRODUCTION',utc=protocol['utc'],files=rows),indent=2),encoding='utf-8')
print(json.dumps(protocol,indent=2));print('Frozenfiles:',len(rows))
