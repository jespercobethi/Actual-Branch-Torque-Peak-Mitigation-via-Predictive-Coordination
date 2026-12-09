from g2_common import *
import re,ctypes,ctypes.wintypes as wt
assert read(P2/'AH_static_study.json')['all_mesh_and_L_gates_pass']
current=read(P2/'transient_study_partial.json');write(E2/'segmented_loose_residual_results_preserved.json',current)
log=(ROOT/'logs/g2_transient_study.log').read_text(encoding='utf-8',errors='replace');pids=[int(x) for x in re.findall(r'process ID (\d+)',log)]
k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD];k.OpenProcess.restype=wt.HANDLE;k.CloseHandle.argtypes=[wt.HANDLE]
live=[]
for pid in pids:
 h=k.OpenProcess(0x1000,False,pid)
 if h:live.append(pid);k.CloseHandle(h)
record=dict(utc=utc(),reason='Temporal loss gate failed between250/125us; sampling-rate-scaled rotor-loss texture requires a fixed125us tighter nonlinear residual control before further refinement',
  completed_rows_preserved=len(current['points']),physical_parameters_and_acceptance_thresholds_unchanged=True,unfinished_62p5us_point_not_accepted=True)
if live:
 pid=live[-1];project=W2/'models/RotatingAH20C/RotatingAH20C.aedt'
 app=setup_aedt()(project=str(project),design='G2Sector',version='2024.2',non_graphical=True,new_desktop=False,aedt_process_id=pid)
 assert app.desktop_class.aedt_process_id==pid;app.desktop_class.stop_simulations(clean_stop=True);app.save_project();app.release_desktop(close_projects=True,close_desktop=True);record['owned_pid']=pid
record['G1_unchanged']=guard_G1();write(E2/'segmented_baseline_controlled_stop.json',record)
progress('NOISY_BASELINE_PRESERVED_AND_CLEAN_STOPPED')
