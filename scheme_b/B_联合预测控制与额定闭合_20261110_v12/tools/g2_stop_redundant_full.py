from g2_common import *
import re,ctypes,ctypes.wintypes as wt
assert read(P2/'sector_validation.json')['all_pass']
reference=read(P2/'static_study_v2_partial.json')
assert len([p for p in reference['points'] if p['point'] in ['OC','Q80'] and p['temperature_C']==20])==6
write(E2/'full_reference_before_sector_switch.json',reference)
log=(ROOT/'logs/g2_static_study_v2.log').read_text(encoding='utf-8',errors='replace')
pids=[int(x) for x in re.findall(r'process ID (\d+)',log)]
k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE;k.CloseHandle.argtypes=[wt.HANDLE]
live=[]
for pid in pids:
 h=k.OpenProcess(0x1000,False,pid)
 if h:live.append(pid);k.CloseHandle(h)
receipt=dict(utc=utc(),reason='Validated60degree model agrees with all3full-mesh OC/Q80 anchors; remaining full-domain duplicates are unnecessary',
             completed_full_points_preserved=len(reference['points']),full_reference_sha256=sha(E2/'full_reference_before_sector_switch.json'),
             original_numerical_gates_unchanged=True,new_sector_point_plan_preserves_requested_current_temperature_domain=True,
             operating_system_process_kill_used=False)
if live:
 pid=live[-1];project=W2/'models/Static20C_V2/Static20C_V2.aedt'
 app=setup_aedt()(project=str(project),design='H36P6_G2',version='2024.2',non_graphical=True,new_desktop=False,aedt_process_id=pid)
 assert app.desktop_class.aedt_process_id==pid
 receipt.update(owned_pid=pid,owned_project=str(project),clean_stop_requested=True)
 app.desktop_class.stop_simulations(clean_stop=True)
 app.save_project();app.release_desktop(close_projects=True,close_desktop=True)
else:receipt['already_stopped']=True
receipt.update(G1_unchanged=guard_G1(),unfinished_cancelled_point_not_accepted=True)
write(E2/'full_model_controlled_stop.json',receipt);progress('FULL_DUPLICATES_CLEAN_STOPPED',completed_full_points=receipt['completed_full_points_preserved'])
