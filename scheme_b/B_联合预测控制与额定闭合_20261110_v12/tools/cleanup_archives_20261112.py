"""User-authorized removal of the enumerated research ZIPs, with receipts."""
from common import *
from storage_no_C import *
import argparse
import collections
import io
import os
import shutil
import stat
import time
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument('--phase', required=True, choices=['prepare', 'commit', 'verify'])
args = parser.parse_args()
plan_path = ROOT / 'evidence/archive_cleanup_plan_20261112.json'
plan = read(plan_path)
roots = [Path(p).resolve(strict=True) for p in plan['allowed_roots']]
preserve = Path(plan['preservation_root'])
prepared_path = ROOT / 'evidence/archive_cleanup_prepared_20261112.json'
commit_path = ROOT / 'evidence/archive_cleanup_commit_20261112.json'
progress_path = ROOT / 'evidence/archive_cleanup_progress_20261112.json'
archive_extensions = {'.zip', '.7z', '.rar', '.gz', '.bz2', '.xz'}
start = time.monotonic()


def safe(path, extra_roots=()):
    p = Path(path)
    q = p.resolve(strict=True)
    assert q.drive.upper() in ('D:', 'E:'), str(q)
    assert str(q).casefold() == str(p).casefold(), 'Refuse a redirected path'
    assert any(q.is_relative_to(base) and q != base for base in [*roots, *extra_roots])
    for parent in [q, *q.parents]:
        assert not parent.is_symlink() and not parent.is_junction(), str(parent)
    assert q.is_file()
    return q


def allocated(path):
    from storage_allocation_native import allocated as native_allocated
    return native_allocated(path)


def volumes():
    return {drive: dict(zip(('total', 'used', 'free'), shutil.disk_usage(drive))) for drive in ('D:/', 'E:/')}


def progress(phase, **data):
    row = dict(utc=utc(), phase=phase, elapsed_s=time.monotonic()-start, **data)
    write(progress_path, row)
    print(json.dumps(row, ensure_ascii=False), flush=True)


def baseline_paths():
    items = [V10/'src/run_merged_backend96_v2.m', V10/'config/merged_backend.json',
             V10/'reports/merged_backend_acceptance.json', ROOT/'config/experiment_pause_20261111.json',
             ROOT/'reports/round_20261112_r1/round_result.json',
             ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json']
    spec = read(V10/'config/merged_backend.json')
    items.append(Path(spec['exe']))
    for folder in [Path('E:/B_remaining_optimization_20261109_v4/csim/inputs'),
                   Path('E:/B_commonmode_energy_model_20261110_v10/merged')]:
        items.extend(sorted(p for p in folder.iterdir() if p.is_file()))
    manifest = read(G1/'evidence/final_artifact_manifest.json')
    items.extend(G1/q['path'] for q in manifest['files'])
    g0 = BASE/'G0_软件与证据修复_20261105_v1'
    cert = read(g0/'G0_ACCEPTANCE_DONE.json')
    items.append(g0/'G0_ACCEPTANCE_DONE.json')
    for base, key in [(g0, 'accepted_artifact_hashes'), (Path(cert['run_root']), 'accepted_run_evidence_hashes')]:
        items.extend(base/rel for rel in cert[key])
    design = read(ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json')
    items.extend(Path(row['path']) for row in design['source_hashes'])
    for receipt in ['em/local_angle_validation_receipt.json', 'em/incremental_mesh_receipt_v2.json']:
        items.extend(Path(row['project']) for row in read(ROOT/receipt)['points'])
    return list(dict.fromkeys(items))


def prepare():
    assert not prepared_path.exists() and not preserve.exists(), 'Refuse overwriting a preparation'
    assert plan['status'] == 'PLAN_ONLY_NO_DELETION' and plan['archive_count'] == 291
    assert shutil.disk_usage('E:/').free > 25*2**30
    before = volumes()
    preserve.mkdir()
    files = collections.defaultdict(list)
    search_roots = list(roots)
    survey = read(ROOT/'reports/实验磁盘占用盘点_20261112.json')
    search_roots += [Path(q['path']).resolve() for q in survey['roots'] if q['scope'] == 'shared_original']
    extra = Path('D:/三电机设计与实际支路峰值约束')
    if extra.is_dir():
        search_roots.append(extra.resolve())
    selected_paths = {str(Path(q['path'])).casefold() for q in plan['archives']}
    for base in dict.fromkeys(search_roots):
        for directory, dirs, names in os.walk(base, followlinks=False):
            here = Path(directory)
            dirs[:] = [v for v in dirs if not (here/v).is_symlink() and not (here/v).is_junction()
                       and v not in ('.venv', 'site-packages')]
            for name in names:
                p = here/name
                if p.is_symlink() or p.is_junction() or p.suffix.lower() in archive_extensions:
                    continue
                files[(name.casefold(), p.stat().st_size)].append(p)
    cache = {}
    def digest(p):
        key = str(p)
        if key not in cache:
            cache[key] = sha(p)
        return cache[key]
    runtime = []
    for i, p in enumerate(baseline_paths(), 1):
        safe(p)
        assert p.suffix.lower() not in archive_extensions, 'Baseline unexpectedly depends on an archive'
        runtime.append(dict(path=str(p), bytes=p.stat().st_size, sha256=digest(p)))
        if i % 300 == 0:
            progress('HASH_PROTECTED_RUNTIME_AND_FROZEN_EVIDENCE', files=i)
    # Keep old source/engineering/report versions that are unique to a ZIP.
    # Explicitly discarded rejected raw traces are the only excluded contents.
    rows, saved = [], []
    nested_removed = []
    for index, row in enumerate(plan['archives'], 1):
        p = safe(row['path'])
        info = p.stat()
        assert info.st_size == row['bytes']
        archive_sha = digest(p)
        expected = row.get('raw_archive', {}).get('declared_archive_sha256')
        expected = expected or row.get('protected_metadata', {}).get('expected_sha256')
        assert not expected or archive_sha == expected, 'Archive changed since its source manifest'
        record = dict(path=str(p), bytes=info.st_size, allocated_bytes=allocated(p), sha256=archive_sha,
                      mtime_ns=info.st_mtime_ns, inode=info.st_ino, classification=row['classification'], members=[])
        if row['classification'] == 'UNIQUE_REJECTED_DEVELOPMENT_RAW':
            record['disposition'] = 'USER_AUTHORIZED_DISCARD_OF_REJECTED_FULL_RAW_TRACES'
            record['discarded_raw_members'] = row['raw_archive']['members']
        else:
            package_id = f'{index:03d}_{archive_sha[:12]}'
            package_base = preserve/package_id
            force_snapshot = row['classification'] == 'PROTECTED_FROZEN_EVIDENCE'
            with zipfile.ZipFile(p) as z:
                def members(container, dest_base, ancestry=''):
                    for member in container.infolist():
                        if member.is_dir():
                            continue
                        rel = Path(member.filename.replace('\\', '/'))
                        assert rel.parts and not rel.is_absolute() and '..' not in rel.parts
                        assert all(':' not in part for part in rel.parts)
                        assert not stat.S_ISLNK(member.external_attr >> 16)
                        label = ancestry+member.filename
                        if rel.suffix.lower() == '.zip':
                            # Nested ZIPs are expanded in memory rather than retained as new ZIPs.
                            assert member.file_size < 256*2**20
                            body = container.read(member)
                            nested_removed.append(dict(archive=str(p), member=label, bytes=len(body),
                                                       sha256=hashlib.sha256(body).hexdigest()))
                            with zipfile.ZipFile(io.BytesIO(body)) as child:
                                members(child, dest_base/rel.with_suffix(''), label+'!/')
                            continue
                        assert rel.suffix.lower() not in archive_extensions
                        h = hashlib.sha256()
                        with container.open(member) as stream:
                            for block in iter(lambda:stream.read(2**20), b''):
                                h.update(block)
                        wanted = h.hexdigest()
                        candidates = files[(rel.name.casefold(), member.file_size)]
                        retained = None
                        if not force_snapshot:
                            for candidate in candidates:
                                if digest(candidate) == wanted:
                                    retained = candidate
                                    break
                        newly_saved = retained is None
                        if newly_saved:
                            retained = dest_base/rel
                            retained.parent.mkdir(parents=True, exist_ok=True)
                            assert retained.resolve().is_relative_to(preserve.resolve())
                            assert not retained.exists(), 'Duplicate ZIP member destination'
                            with container.open(member) as stream, retained.open('xb') as out:
                                shutil.copyfileobj(stream, out, 2**20)
                                out.flush()
                                os.fsync(out.fileno())
                            assert retained.stat().st_size == member.file_size and sha(retained) == wanted
                            cache[str(retained)] = wanted
                            files[(retained.name.casefold(), member.file_size)].append(retained)
                            saved.append(dict(path=str(retained), bytes=member.file_size,
                                              allocated_bytes=allocated(retained), sha256=wanted))
                        record['members'].append(dict(member=label, bytes=member.file_size, sha256=wanted,
                                                      retained_path=str(retained), newly_saved=newly_saved))
                members(z, package_base)
            record['disposition'] = 'ALL_NONCONTAINER_CONTENTS_PRESERVED_LOOSE_WITH_SHA256'
        rows.append(record)
        if index % 4 == 0 or index == len(plan['archives']):
            progress('PREPARE_AND_PRESERVE', completed_archives=index, planned=plan['archive_count'],
                     preserved_files=len(saved), preserved_bytes=sum(q['bytes'] for q in saved))
    result = dict(utc=utc(), status='PREPARED_NO_ARCHIVES_DELETED', plan_sha256=sha(plan_path),
                  authorization=plan['authorization'], archives=rows, protected_files=runtime,
                  preservation_root=str(preserve), newly_preserved_files=saved, nested_ZIP_containers_removed=nested_removed,
                  volumes_before=before, volumes_after_preservation=volumes(), excluded_dependency_fixtures=plan['excluded_dependency_fixtures'],
                  experiments_resumed=False, C_project_writes=False)
    write(prepared_path, result)
    write(preserve/'CONTENT_MAP.json', result)
    progress('PREPARED_NO_DELETION', archives=len(rows), preserved_files=len(saved),
             preserved_GiB=sum(q['bytes'] for q in saved)/2**30)


def commit():
    prep = read(prepared_path)
    assert prep['status'] == 'PREPARED_NO_ARCHIVES_DELETED' and prep['plan_sha256'] == sha(plan_path)
    assert not commit_path.exists(), 'Refuse reusing a commit receipt'
    # Check every deletion target before the first deletion; individual files only.
    for row in prep['archives']:
        p = safe(row['path'])
        info = p.stat()
        assert p.suffix.lower() == '.zip'
        assert (info.st_size, info.st_mtime_ns, info.st_ino) == (row['bytes'], row['mtime_ns'], row['inode'])
        # Capture FileStandardInfo allocation immediately before deletion. The
        # preparation's compression-API values were not cluster allocation.
        row['allocated_bytes'] = allocated(p)
    for row in prep['newly_preserved_files']:
        p = safe(row['path'], (preserve.resolve(),))
        assert p.stat().st_size == row['bytes'] and sha(p) == row['sha256']
    result = dict(utc=utc(), status='DELETION_IN_PROGRESS', preparation_sha256=sha(prepared_path),
                  deleted=[], excluded_dependency_fixtures=plan['excluded_dependency_fixtures'],
                  C_project_writes=False, experiments_resumed=False)
    write(commit_path, result)
    for i, row in enumerate(prep['archives'], 1):
        p = safe(row['path'])
        info = p.stat()
        assert (info.st_size, info.st_mtime_ns, info.st_ino) == (row['bytes'], row['mtime_ns'], row['inode'])
        p.unlink()
        assert not p.exists()
        result['deleted'].append(dict(path=str(p), bytes=row['bytes'], allocated_bytes=row['allocated_bytes'],
                                      sha256=row['sha256'], disposition=row['disposition'], deleted_utc=utc()))
        write(commit_path, result)
        if i % 20 == 0 or i == len(prep['archives']):
            progress('DELETE_EXACT_ENUMERATED_ZIP_FILES', deleted=i, planned=len(prep['archives']))
    result.update(status='ALL_ENUMERATED_RESEARCH_ZIPS_REMOVED', end_utc=utc(),
                  deleted_bytes=sum(q['bytes'] for q in result['deleted']),
                  deleted_allocated_bytes=sum(q['allocated_bytes'] for q in result['deleted']),
                  volumes_after=volumes())
    write(commit_path, result)
    write(ROOT/'config/archive_retention_20261112.json', dict(utc=utc(),
          status='ALL_ENUMERATED_RESEARCH_ZIPS_REMOVED_BY_USER_REQUEST',
          receipt=str(commit_path), preparation=str(prepared_path), preservation_root=str(preserve),
          discarded_rejected_raw_archives=264, discarded_rejected_raw_members=3168,
          original_raw_timing_is_not_recoverable=True,
          current_round_source_snapshot_preserved_as_loose_files=True,
          original_records_are_historical_not_rewritten=True))
    progress('ARCHIVE_DELETION_COMPLETE', archives=len(result['deleted']), deleted_GiB=result['deleted_bytes']/2**30)


def verify():
    prep, done = read(prepared_path), read(commit_path)
    assert done['status'] == 'ALL_ENUMERATED_RESEARCH_ZIPS_REMOVED'
    failures = []
    for row in done['deleted']:
        if Path(row['path']).exists():
            failures.append(dict(path=row['path'], reason='deleted_archive_reappeared'))
    for index, row in enumerate(prep['protected_files'], 1):
        p = Path(row['path'])
        if not p.is_file() or p.stat().st_size != row['bytes'] or sha(p) != row['sha256']:
            failures.append(dict(path=str(p), reason='protected_runtime_or_frozen_file_changed'))
        if index % 300 == 0:
            progress('VERIFY_MAIN_INPUTS_REFERENCE_AND_ORIGINAL_EVIDENCE', files=index)
    retained = {}
    for archive in prep['archives']:
        for member in archive['members']:
            retained[member['retained_path']] = member
    for p, row in retained.items():
        q = Path(p)
        if not q.is_file() or q.stat().st_size != row['bytes'] or sha(q) != row['sha256']:
            failures.append(dict(path=p, reason='preserved_member_missing_or_changed'))
    leftovers = []
    for base in [*roots, preserve]:
        for directory, dirs, files in os.walk(base, followlinks=False):
            here = Path(directory)
            dirs[:] = [v for v in dirs if not (here/v).is_symlink() and not (here/v).is_junction()]
            leftovers.extend(str(here/v) for v in files if Path(v).suffix.lower() == '.zip')
    if leftovers:
        failures.extend(dict(path=p, reason='remaining_research_ZIP') for p in leftovers)
    for row in plan['excluded_dependency_fixtures']:
        assert Path(row['path']).is_file() and Path(row['path']).stat().st_size == row['bytes']
    moved = read(ROOT/'reports/C盘实验目录迁移与清除_20261111.json')
    C_absent = all(not Path(p).exists() for p in moved['source_directories'])
    assert C_absent
    saved_allocated = sum(allocated(Path(q['path'])) for q in prep['newly_preserved_files'])
    report = dict(utc=utc(), status='PASS_ARCHIVE_REMOVAL_AND_RETAINED_EVIDENCE' if not failures else 'FAIL',
                  deleted_archives=len(done['deleted']), deleted_bytes=done['deleted_bytes'],
                  deleted_GiB=done['deleted_bytes']/2**30, deleted_allocated_bytes=done['deleted_allocated_bytes'],
                  preserved_files=len(prep['newly_preserved_files']), preserved_bytes=sum(q['bytes'] for q in prep['newly_preserved_files']),
                  preserved_allocated_bytes=saved_allocated,
                  net_data_allocated_reduction_GiB=(done['deleted_allocated_bytes']-saved_allocated)/2**30,
                  protected_runtime_and_frozen_files_checked=len(prep['protected_files']),
                  retained_content_files_checked=len(retained), failed_checks=failures,
                  remaining_project_ZIPs=leftovers, excluded_dependency_fixtures=plan['excluded_dependency_fixtures'],
                  volumes_before=prep['volumes_before'], volumes_after=volumes(), preservation_root=str(preserve),
                  source_ZIP_container_removed_but_all_members_preserved=True,
                  discarded_rejected_raw_archives=264, discarded_rejected_raw_members=3168,
                  experiments_resumed=False, C_owned_experiment_directories_absent=C_absent, C_project_writes=False,
                  verification='Read-only SHA256 of protected entry, executable, inputs, reference, original G0/G1 evidence and retained archive contents; no simulation rerun')
    report['allocation_method'] = 'FileStandardInfo.AllocationSize; GetCompressedFileSizeW only for compressed/sparse files; excludes cleanup receipts and directory/MFT metadata'
    write(ROOT/'reports/全部项目ZIP清理与完整性复核_20261112.json', report)
    lines = ['# 全部项目ZIP清理与完整性复核', '', f'状态：{report["status"]}', '',
             f'删除 {report["deleted_archives"]} 个项目ZIP，压缩文件合计 {report["deleted_GiB"]:.6f} GiB。',
             f'包内唯一源码、工程/报告证据等保留 {report["preserved_files"]} 个文件，逻辑大小 {report["preserved_bytes"]/2**30:.6f} GiB。',
             f'扣除新保留文件后的数据分配量减少 {report["net_data_allocated_reduction_GiB"]:.6f} GiB（不含新台账和文件系统元数据）。',
             f'保留目录：`{preserve}`。逐成员路径与SHA映射：该目录 `CONTENT_MAP.json`。',
             '', '264个淘汰开发归档（3168条完整轨迹）按用户要求删除，原始完整波形/计时大多不再可恢复。未改写旧历史结果或将失败改为通过。',
             '当前轮源码ZIP已去除容器，所有源码/合同成员作为独立快照保留；旧报告内ZIP路径保留作历史记录，新状态以此次清理台账为准。',
             f'主程序、输入、参考结果及原G0/G1冻结文件共核对 {len(prep["protected_files"])} 项；归档保留内容核对 {len(retained)} 项。',
             '没有启动新实验。没有向C盘写入项目数据。Python库内6个安装测试夹具未删除。',
             '', '## 删除文件', '', '| 路径 | GiB |', '|---|---:|']
    lines += [f'| `{q["path"]}` | {q["bytes"]/2**30:.6f} |' for q in done['deleted']]
    (ROOT/'reports/全部项目ZIP清理与完整性复核_20261112.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    progress('FINAL_VERIFICATION_COMPLETE', status=report['status'], failed_checks=len(failures),
             net_data_allocated_reduction_GiB=report['net_data_allocated_reduction_GiB'])
    assert not failures


{'prepare': prepare, 'commit': commit, 'verify': verify}[args.phase]()
