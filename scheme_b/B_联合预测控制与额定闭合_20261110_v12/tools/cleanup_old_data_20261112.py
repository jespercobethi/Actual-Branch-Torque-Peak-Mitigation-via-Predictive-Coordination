"""Delete only the approved old numeric list and three explicitly named trees."""
from common import *
from storage_no_C import *
from storage_allocation_native import allocated
import argparse
import os
import shutil
import stat
import time

parser = argparse.ArgumentParser()
parser.add_argument('--phase', required=True, choices=['prepare','commit','verify'])
args = parser.parse_args()
plan_path = ROOT/'evidence/latest_data_cleanup_plan_20261112_v2.json'
plan = read(plan_path)
roots = [Path(p) for p in plan['scheme_roots']]
shared = [Path(p) for p in plan['shared_directories']]
allowed_shared = {Path('D:/Three motors journal'),Path('D:/三电机论文复现包_20261011'),Path('D:/三电机Origin绘图数据_20261011')}
assert set(shared)==allowed_shared
support = Path(plan['support_root'])
prepared_path = ROOT/'evidence/latest_data_cleanup_prepared_20261112.json'
done_path = ROOT/'evidence/latest_data_cleanup_commit_20261112.json'
ops_path = ROOT/'evidence/latest_data_cleanup_operations_20261112.jsonl'
start = time.monotonic()


def progress(phase, **values):
    row = dict(utc=utc(),phase=phase,elapsed_s=time.monotonic()-start,**values)
    write(ROOT/'evidence/latest_data_cleanup_progress_20261112.json',row)
    print(json.dumps(row,ensure_ascii=False),flush=True)


def volumes():
    return {p:dict(zip(('total','used','free'),shutil.disk_usage(p))) for p in ('D:/','E:/')}


def safe(path, bases):
    p = Path(path)
    q = p.resolve(strict=True)
    assert q.drive.upper() in ('D:','E:') and str(q).casefold()==str(p).casefold()
    assert any(q.is_relative_to(base) and q!=base for base in bases)
    for parent in [q,*q.parents]:
        assert not parent.is_symlink() and not parent.is_junction(), str(parent)
    assert q.is_file()
    return q


def unchanged(row, bases):
    p = safe(row['path'],bases)
    info = p.stat()
    assert (info.st_size,info.st_mtime_ns,info.st_ino)==(row['bytes'],row['mtime_ns'],row['inode']),str(p)
    return p


def protected_assets():
    files = {row['path']:None for row in plan['retained_numerical_files']}
    files.update({p:None for p in plan['retained_exact_files']})
    round_manifest = read(ROOT/'evidence/round_20261112_r1/raw_file_manifest.json')
    for row in round_manifest['files']:
        files[str(Path(round_manifest['root'])/row['relative'])]=row['sha256']
    for row in read(ROOT/'config/data_cleanup_20261111.json')['protected']:
        files[str(Path(row['path']))]=row['sha256']
    for row in read(ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json')['source_hashes']:
        files[str(Path(row['path']))]=row['sha256']
    for name in ['frozen_policy.json','pipeline_frozen.json']:
        q=read(ROOT/'evidence/round_20261112_r1'/name)
        for row in q.get('source_files',q.get('files',[])):
            files[str(Path(row['path']))]=row['sha256']
    for folder in [V10/'src',V10/'config',ROOT/'src',ROOT/'config',G1/'src',G1/'config']:
        for p in folder.rglob('*'):
            if p.is_file() and not p.is_symlink() and p.suffix.lower() in {'.m','.c','.h','.json','.mat'}:
                files.setdefault(str(p),None)
    return files


def prepare():
    assert not prepared_path.exists() and not support.exists()
    assert plan['status']=='ENUMERATED_NO_DELETION'
    assert not {q['path'] for q in plan['delete_numerical_files']}&set(protected_assets())
    initial_volumes=volumes()
    support.mkdir()
    records=[]
    assets=protected_assets()
    for i,(name,expected) in enumerate(assets.items(),1):
        p=safe(name,roots)
        actual=sha(p)
        assert not expected or actual==expected,'Existing protected evidence changed: '+name
        records.append(dict(path=str(p),bytes=p.stat().st_size,sha256=actual))
        if i%100==0:
            progress('VERIFY_KEEP_DATA_BEFORE_DELETION',checked=i,planned=len(assets))
    for i,row in enumerate(plan['delete_numerical_files'],1):
        p=unchanged(row,roots)
        assert p.suffix.lower() in plan['numerical_suffixes']
        if i%3000==0:progress('VALIDATE_EXACT_OLD_DATA_TARGETS',files=i)
    for base in shared:
        assert base in allowed_shared and base.parent==Path('D:/')
        assert base.resolve(strict=True)==base and base.is_dir() and not base.is_symlink() and not base.is_junction()
    for row in plan['delete_shared_files']:
        unchanged(row,shared)
    old_manifest=read(G1/'evidence/final_artifact_manifest.json')
    erased={q['path'] for q in plan['delete_numerical_files']}
    retired=[dict(path=str(G1/q['path']),sha256=q['sha256']) for q in old_manifest['files'] if str(G1/q['path']) in erased]
    result=dict(utc=utc(),status='PREPARED_VERIFIED_KEEP_DATA_NO_DELETION',plan_sha256=sha(plan_path),
                protected_files=records,original_G1_raw_entries_retired_by_user=retired,
                volumes_before=initial_volumes,latest_round=plan['latest_round'],
                experiments_resumed=False,C_project_writes=False)
    write(prepared_path,result)
    write(support/'LATEST_RETAINED_DATA_MANIFEST.json',result)
    progress('PREPARATION_COMPLETE',protected_files=len(records),delete_numerical_files=len(erased),
             G1_historical_raw_members_retired=len(retired))


def remove_readonly(func,path,exc):
    p=Path(path)
    assert any(p.is_relative_to(base) and p!=base for base in shared)
    assert not p.is_symlink() and not p.is_junction()
    assert any(p.resolve(strict=True).is_relative_to(base) for base in shared)
    os.chmod(p,stat.S_IREAD|stat.S_IWRITE)
    func(path)


def commit():
    prep=read(prepared_path)
    assert prep['status']=='PREPARED_VERIFIED_KEEP_DATA_NO_DELETION' and prep['plan_sha256']==sha(plan_path)
    assert not done_path.exists() and not ops_path.exists()
    # Recheck absolute, nonredirected targets before any deletion. No path from
    # PowerShell is passed to another shell; unlink/rmtree run natively here.
    for row in plan['delete_numerical_files']:
        unchanged(row,roots)
    for base in shared:
        assert base in allowed_shared and base.parent==Path('D:/')
        assert base.resolve(strict=True)==base and not base.is_symlink() and not base.is_junction()
    for row in plan['delete_shared_files']:
        unchanged(row,shared)
    result=dict(utc=utc(),status='DELETION_IN_PROGRESS',plan_sha256=sha(plan_path),
                prepared_sha256=sha(prepared_path),deleted_numerical_files=0,
                deleted_numerical_allocated_bytes=0,removed_shared_directories=[],failures=[],
                experiments_resumed=False,C_project_writes=False)
    write(done_path,result)
    with ops_path.open('x',encoding='utf-8') as log:
        for i,row in enumerate(plan['delete_numerical_files'],1):
            try:
                p=unchanged(row,roots)
                try:p.unlink()
                except PermissionError:
                    os.chmod(p,stat.S_IREAD|stat.S_IWRITE);p.unlink()
                assert not p.exists()
                result['deleted_numerical_files']+=1
                result['deleted_numerical_allocated_bytes']+=row['allocated_bytes']
                log.write(json.dumps(dict(utc=utc(),operation='DELETE_OLD_NUMERICAL_FILE',path=str(p),bytes=row['bytes'],allocated_bytes=row['allocated_bytes']),ensure_ascii=False)+'\n')
            except Exception as exc:
                result['failures'].append(dict(path=row['path'],error=str(exc)))
            if i%1000==0 or i==len(plan['delete_numerical_files']):
                log.flush();os.fsync(log.fileno());write(done_path,result)
                progress('DELETE_OLD_NUMERICAL_DATA',processed=i,deleted=result['deleted_numerical_files'],failures=len(result['failures']))
        assert sys.version_info>=(3,8),'Windows junction-safe rmtree is required'
        for base in shared:
            assert base in allowed_shared and base.parent==Path('D:/') and base.drive.upper()=='D:'
            assert base.resolve(strict=True)==base and base.is_dir() and not base.is_symlink() and not base.is_junction()
            # Python >=3.8 on Windows removes junctions without traversing their targets.
            shutil.rmtree(base,onexc=remove_readonly)
            assert not base.exists()
            result['removed_shared_directories'].append(str(base))
            log.write(json.dumps(dict(utc=utc(),operation='DELETE_USER_NAMED_SHARED_DIRECTORY',path=str(base)),ensure_ascii=False)+'\n')
            log.flush();os.fsync(log.fileno());write(done_path,result)
            progress('DELETE_NAMED_SHARED_DIRECTORY',path=str(base),absent=True)
    result.update(status='ALL_REQUESTED_OLD_DATA_AND_SHARED_REMOVED' if not result['failures'] else 'PARTIAL_FAILURE',
                  end_utc=utc(),shared_deleted_allocated_bytes=sum(q['allocated_bytes'] for q in plan['delete_shared_files']),
                  volumes_after=volumes(),operations_sha256=sha(ops_path))
    write(done_path,result)
    assert not result['failures'],result['failures'][:3]
    write(ROOT/'config/data_retention_current_20261112.json',dict(utc=utc(),
          status='LATEST_DIRECTION_RETAINED_OLD_NUMERICAL_AND_SHARED_REMOVED_BY_USER',
          latest_round=plan['latest_round'],support_root=str(support),
          stable_main_entry=str(V10/'src/run_merged_backend96_v2.m'),
          stable_inputs='E:/B_remaining_optimization_20261109_v4/csim/inputs',
          stable_reference='E:/B_commonmode_energy_model_20261110_v10/merged',
          current_controller_selected='shortdelay_s900',current_controller_adopted=False,
          G1_full_gate_pass=False,conditional_motor_design='80A phase peak/200rpm/200V',
          removed_shared_directories=result['removed_shared_directories'],
          original_full_G1_raw_inventory_retired_files=len(prep['original_G1_raw_entries_retired_by_user']),
          historical_manifest_integrity_passes_are_pre_cleanup_snapshots=True,
          older_numeric_file_restore_not_available=True,
          old_results_not_relabelled_or_recomputed=True,experiments_resumed=False,C_project_writes=False))
    progress('DELETION_COMPLETE',deleted_files=result['deleted_numerical_files'],
             nominal_allocated_released_GiB=(result['deleted_numerical_allocated_bytes']+result['shared_deleted_allocated_bytes'])/2**30)


def verify():
    prep,done=read(prepared_path),read(done_path)
    assert done['status']=='ALL_REQUESTED_OLD_DATA_AND_SHARED_REMOVED'
    failures=[]
    for row in plan['delete_numerical_files']:
        if Path(row['path']).exists():failures.append(dict(path=row['path'],reason='old_numeric_still_exists'))
    for base in shared:
        if base.exists():failures.append(dict(path=str(base),reason='shared_directory_still_exists'))
    for i,row in enumerate(prep['protected_files'],1):
        p=Path(row['path'])
        if not p.is_file() or p.stat().st_size!=row['bytes'] or sha(p)!=row['sha256']:
            failures.append(dict(path=str(p),reason='protected_current_data_or_source_changed'))
        if i%100==0:progress('VERIFY_RETAINED_CURRENT_DATA_AFTER_DELETION',checked=i,planned=len(prep['protected_files']))
    migrated=read(ROOT/'reports/C盘实验目录迁移与清除_20261111.json')
    assert all(not Path(p).exists() for p in migrated['source_directories'])
    result=dict(utc=utc(),status='PASS_CURRENT_DATA_UNCHANGED_OLD_DATA_REMOVED' if not failures else 'FAIL',
                failed_checks=failures,protected_files_checked=len(prep['protected_files']),
                current_round_raw_manifest_fully_preserved=True,deleted_numerical_files=done['deleted_numerical_files'],
                old_numerical_deleted_GiB=done['deleted_numerical_allocated_bytes']/2**30,
                shared_deleted_GiB=done['shared_deleted_allocated_bytes']/2**30,
                removed_shared_directories=done['removed_shared_directories'],
                retained_numerical_GiB=plan['retained_numerical_GiB'],
                original_G1_raw_entries_retired_by_user=len(prep['original_G1_raw_entries_retired_by_user']),
                historical_outcomes_not_rewritten=True,volumes_before=prep['volumes_before'],volumes_after=volumes(),
                runtime_smoke_pending=True,new_independent_experiments=0,C_project_writes=False)
    write(ROOT/'reports/latest_data_cleanup_integrity_20261112.json',result)
    progress('INTEGRITY_VERIFICATION_COMPLETE',status=result['status'],failures=len(failures))
    assert not failures


{'prepare':prepare,'commit':commit,'verify':verify}[args.phase]()
