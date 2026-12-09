"""User-authorized copy, SHA verification, then removal of owned C workspaces.

Fixed exact allowlist. No symlinks/junctions, no cross-shell deletion,
no source deletion until EVERY destination and remaining source is verified.
"""
from common import *
import os,shutil,stat,time
DOCS=Path('C:/Users/xuan1/Documents').resolve();DEST=Path('E:/B_scheme_workspaces_C_to_E_20261111_v1').resolve()
NAMES=['B_G1_capacity_prearm_20261111_v30','B_G1_causal_credit_reserve_20261111_v32','B_G1_full_allocation_20261111_v29','B_G1_governor_feedback_20261111_v28','B_G1_joint_forward_QP_20261111_v27','B_G1_joint_forward_QP_20261111_v27_v2','B_G1_lead_modal_damping_20261111_v31','B_G1_robust_recovery_20261111_v26','B_scheme_data_cleanup_20261111_v1']
PLAN=ROOT/'evidence/C_to_E_migration_plan_20261111.json';PROGRESS=ROOT/'evidence/C_to_E_migration_progress_20261111.json';DONE=ROOT/'reports/C盘实验目录迁移与清除_20261111.json';start=time.monotonic()
assert DEST.drive.upper()=='E:' and DEST.parent==Path('E:/').resolve()

def inventory(path):
 path=Path(path);assert path.is_dir() and not path.is_symlink() and not path.is_junction();files=[];dirs=[]
 for parent,children,names in os.walk(path,followlinks=False):
  here=Path(parent)
  for name in children:
   p=here/name;assert not p.is_symlink() and not p.is_junction(),'Refusereparsepoint: '+str(p);dirs.append(str(p.relative_to(path)))
  for name in names:
   p=here/name;assert p.is_file() and not p.is_symlink() and not p.is_junction(),'Refusenonregularfile: '+str(p);files.append(dict(relative=str(p.relative_to(path)),bytes=p.stat().st_size,sha256=sha(p)))
 return dict(directories=sorted(dirs),files=sorted(files,key=lambda q:q['relative']),bytes=sum(q['bytes'] for q in files))

if DONE.exists():
 done=read(DONE);assert done['all_C_source_directories_absent'] and all(not (DOCS/n).exists() for n in NAMES);print('MIGRATION_ALREADY_COMPLETE');raise SystemExit(0)
if PLAN.exists():plan=read(PLAN);assert plan['destination_root']==str(DEST) and [q['name'] for q in plan['workspaces']]==NAMES
else:
 assert not DEST.exists(),'FreshownedErootrequired';workspaces=[]
 for name in NAMES:
  source=DOCS/name;assert source.resolve()==source and source.parent==DOCS and source.name in NAMES
  data=inventory(source);workspaces.append(dict(name=name,source=str(source),destination=str(DEST/name),inventory=data));print('INVENTORIED_C '+name+' bytes='+str(data['bytes']),flush=True)
 protected=read(ROOT/'config/data_cleanup_20261111.json')['protected'];assert all(sha(q['path'])==q['sha256'] for q in protected)
 plan=dict(utc=utc(),status='FROZEN_BEFORE_COPY_OR_DELETE',explicit_user_authorization='迁移完之后清除C盘的东西',destination_root=str(DEST),workspaces=workspaces,total_files=sum(len(q['inventory']['files']) for q in workspaces),total_bytes=sum(q['inventory']['bytes'] for q in workspaces),protected_main=protected,no_C_junction_or_placeholder_will_be_created=True)
 assert shutil.disk_usage(DEST.anchor).free>plan['total_bytes']+10*2**30,'Keep10GiBfreeonE';write(PLAN,plan);DEST.mkdir()
copied=0
for group in plan['workspaces']:
 src=Path(group['source']);dst=Path(group['destination']);assert src.parent==DOCS and src.name in NAMES and dst.parent==DEST and dst.name==src.name
 dst.mkdir(exist_ok=True)
 for rel in group['inventory']['directories']:(dst/rel).mkdir(exist_ok=True,parents=True)
 for item in group['inventory']['files']:
  old=src/item['relative'];new=dst/item['relative'];assert new.resolve().is_relative_to(dst.resolve())
  if new.exists():assert new.stat().st_size==item['bytes'] and sha(new)==item['sha256'],'Refuseoverwritingdifferentdestination'
  else:
   assert old.exists() and old.stat().st_size==item['bytes'] and sha(old)==item['sha256'],'Sourcechangedbeforecopy';new.parent.mkdir(exist_ok=True,parents=True);shutil.copy2(old,new)
  copied+=1
  if copied%10==0:write(PROGRESS,dict(utc=utc(),phase='COPYING',completed_files=copied,total_files=plan['total_files'],workspace=group['name'],source_deleted=False))
 actual=inventory(dst);assert actual==group['inventory'],'Destinationinventorymismatch';print('COPIED_AND_SHA_VERIFIED '+group['name'],flush=True)
write(PROGRESS,dict(utc=utc(),phase='ALL_DESTINATIONS_VERIFIED_BEFORE_ANY_DELETION',completed_files=copied,total_files=plan['total_files'],source_deleted=False))
# Recheck every source against the frozen pre-copy inventory before clearing C.
for group in plan['workspaces']:
 src=Path(group['source']);dst=Path(group['destination']);assert inventory(dst)==group['inventory']
 if src.exists():assert src.resolve()==src and src.parent==DOCS and src.name in NAMES and inventory(src)==group['inventory'],'Sourcechanged; nodeletionpermitted'
assert all(sha(q['path'])==q['sha256'] for q in plan['protected_main'])
deleted=[]
for group in plan['workspaces']:
 src=Path(group['source']);dst=Path(group['destination']);assert src.parent==DOCS and src.name in NAMES and src.resolve()==src and dst.resolve().is_relative_to(DEST)
 if src.exists():
  # The recursive target is the checked, explicitly named owned workspace.
  assert not src.is_symlink() and not src.is_junction()
  def clear_readonly(function,path,error):
   p=Path(path);assert p.resolve().is_relative_to(src.resolve()) and not p.is_symlink() and not p.is_junction();os.chmod(p,stat.S_IWRITE);function(path)
  shutil.rmtree(src,onexc=clear_readonly)
 assert not src.exists();deleted.append(str(src));write(PROGRESS,dict(utc=utc(),phase='CLEARING_VERIFIED_C_SOURCES',deleted_directories=deleted,verified_destinations=len(plan['workspaces'])));print('CLEARED_C '+group['name'],flush=True)
assert all(not (DOCS/name).exists() for name in NAMES)
for group in plan['workspaces']:assert inventory(Path(group['destination']))==group['inventory']
assert all(sha(q['path'])==q['sha256'] for q in plan['protected_main'])
result=dict(utc=utc(),status='PASS_ALL_WORKSPACES_MOVED_VERIFIED_AND_C_CLEARED',total_files=plan['total_files'],logical_bytes_removed_from_C=plan['total_bytes'],source_directories=deleted,destination_root=str(DEST),all_C_source_directories_absent=True,all_destination_file_SHA256_verified=True,all_protected_main_hashes_unchanged=True,no_C_junctions_created=True,user_files_outside_exact_allowlist_touched=False,elapsed_s=time.monotonic()-start,plan_sha256=sha(PLAN),path_mappings=[dict(old=q['source'],new=q['destination']) for q in plan['workspaces']],free_C_bytes_now=shutil.disk_usage('C:/').free)
write(DONE,result);write(ROOT/'config/active_storage_no_C_20261111.json',dict(utc=utc(),status='NO_PROJECT_EXPERIMENTAL_WRITES_TO_C',work_root=str(DEST),future_work_root=str(DEST/'future_experiments'),temp_root=str(DEST/'_temp'),path_mappings=result['path_mappings'],migration_report=str(DONE),frozen_historical_record_paths_preserved=True));print('C_TO_E_MIGRATION_AND_C_CLEAR_COMPLETE bytes='+str(plan['total_bytes']),flush=True)
