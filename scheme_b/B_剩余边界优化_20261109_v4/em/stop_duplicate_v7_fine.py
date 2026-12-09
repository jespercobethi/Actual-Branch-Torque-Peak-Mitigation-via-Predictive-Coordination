"""Retain both complete temporal points; stop only the redundant owned fine solve."""
from pathlib import Path
import os,json,hashlib,time,shutil
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Desktop
root=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
progress=read(root/'evidence/verified_refinement_progress.json')
assert progress['stage']=='B7_Q80_dt0125_MeshFine' and progress['completed_real_load_points']==2
old=read(root/'em/verified_refinement_partial_v7.json');new=read(root/'config/long_fine_protocol_v8.json')
a=next(p for p in old['plan']['points'] if p['name']=='B7_Q80_dt0125_MeshFine');b=new['points'][0]
for key in ['current','dt','steel','gap','band_segments','stop_s']:assert a[key]==b[key],key
assert old['plan']['source_project_sha256']==new['source_project_sha256']
for p in old['points'][1:]:assert p['verified_actual_load'] and p['periodicity_check']['passed']
fresh=root/'evidence/long_fine_progress_v8.json';assert time.time()-fresh.stat().st_mtime<120
assert read(fresh)['stage']=='B8_Q80_dt0125_MeshFine'
assert not (root/'em/long_fine_receipt_v8.json').exists(),'Inspect completed/failed primary fine job before stopping anything'
snapshot=root/'evidence/v7_temporal_points_retained_before_duplicate_stop.json';assert not snapshot.exists();shutil.copy2(root/'em/verified_refinement_partial_v7.json',snapshot)
d=Desktop(version='2024.2',aedt_process_id=51516,port=51727,new_desktop=False,non_graphical=True,close_on_exit=False)
assert d.odesktop.GetProcessID()==51516 and list(d.odesktop.GetProjectList())==['B4_rotating_loss']
p=d.odesktop.SetActiveProject('B4_rotating_loss');path=str(p.GetPath()).replace('\\','/').lower().rstrip('/')
assert path=='e:/b_remaining_optimization_20261109_v4/em/transient_v7_be_refinement',path
assert d.are_there_simulations_running
receipt=dict(status='VENDOR_CLEAN_STOP_REQUESTED_FOR_REDUNDANT_FINE_COPY',pid=51516,project_path=path,reason='Same physical0.125ms fine point already running longer in v8with explicit8hourlease; both valid v7temporal points retained',
    retained_temporal_source_sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),matched_physical_point={k:a[k] for k in ['current','dt','steel','gap','band_segments','stop_s']},
    primary_fine_job_untouched='long_fine_point_v8',force_kill=False,partial_duplicate_not_called_passed=True)
(root/'evidence/v7_duplicate_clean_stop_intent.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
receipt['stop_requested']=d.stop_simulations(clean_stop=True)
(root/'evidence/v7_duplicate_clean_stop_requested.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8');print(json.dumps(receipt,indent=2))
