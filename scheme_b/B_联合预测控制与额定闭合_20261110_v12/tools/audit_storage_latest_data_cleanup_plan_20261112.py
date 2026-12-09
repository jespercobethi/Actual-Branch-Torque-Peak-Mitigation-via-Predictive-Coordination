"""Enumerate old numerical data and the three user-approved shared trees."""
from common import *
from storage_allocation_native import allocated
import collections
import os
import re

survey = read(ROOT/'reports/实验磁盘占用盘点_清除ZIP后_20261112.json')
roots = [Path(q['path']).resolve(strict=True) for q in survey['roots'] if q['scope']=='scheme_B']
extra = Path('D:/三电机设计与实际支路峰值约束')
if extra.is_dir():
    roots.append(extra.resolve(strict=True))
shared = [Path('D:/Three motors journal'), Path('D:/三电机论文复现包_20261011'), Path('D:/三电机Origin绘图数据_20261011')]
latest = Path(read(ROOT/'reports/round_20261112_r1/round_result.json')['work'])
numeric = {'.bin','.mat','.npz','.npy','.h5','.hdf5','.dat','.csv','.tsv'}
support = Path('E:/B_latest_direction_support_20261112_v1')
assert not support.exists()
assert latest.is_dir() and all(p.is_dir() and p.parent==Path('D:/') for p in shared)
keep_trees = {
    latest: 'Latest complete control validation round, including both MATLAB sessions',
    Path('E:/B_remaining_optimization_20261109_v4/csim/inputs'): 'Stable production entry inputs and parameter metadata',
    Path('E:/B_commonmode_energy_model_20261110_v10/merged'): 'Stable accepted production reference outputs',
    Path('E:/B_five_optimization_20261110_v6/inputs_observed96'): 'Latest selected controller old96 development inputs',
    BASE/'论文初稿_20261027_v1': 'Current manuscript, templates and supporting figures',
}
exact = {}
def keep_file(p, reason):
    p = Path(p)
    assert p.is_file(), str(p)
    exact[str(p)] = reason
for receipt in ['evidence/round_20261112_r1/frozen_policy.json', 'evidence/round_20261112_r1/pipeline_frozen.json']:
    q = read(ROOT/receipt)
    for row in q.get('source_files', q.get('files', [])):
        keep_file(row['path'], 'Current frozen controller or production pipeline source')
development = read(ROOT/'reports/round_20261112_r1/development_decision.json')
for row in development['artifacts']:
    keep_file(row['output'], 'Current selected controller old96 development result')
screen = Path(read(ROOT/'config/round_20261112_r1.json')['screen_folder'])
for p in screen.glob('*__shortdelay_s900.bin'):
    keep_file(p, 'Current selected controller screen and three known-failure regressions')
for p in [WORK/'new_acceptance_v17/V049_calibrated_input.bin', WORK/'inputs_independent_v17/V049_metadata.mat',
          WORK/'new_acceptance_v17/S012_calibrated_input.bin', WORK/'inputs_independent_v17/S012_metadata.mat',
          WORK/'new_acceptance_v25/S011_calibrated_input.bin', Path('D:/B_fresh_inputs_20261111_v25/S011_metadata.mat'),
          G1/'results/stress/summary.csv', G1/'results/validation/summary.csv']:
    keep_file(p, 'Current selected controller regression input or comparator metric table')
g0 = BASE/'G0_软件与证据修复_20261105_v1'
cert = read(g0/'G0_ACCEPTANCE_DONE.json')
keep_file(g0/'G0_ACCEPTANCE_DONE.json', 'Current accepted MATLAB software-route certificate')
for base, key in [(g0,'accepted_artifact_hashes'), (Path(cert['run_root']), 'accepted_run_evidence_hashes')]:
    for rel in cert[key]:
        keep_file(base/rel, 'Seven accepted G0 software-route evidence hashes')
for row in read(ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json')['source_hashes']:
    keep_file(row['path'], 'Current 80A/200rpm/200V conditional motor certificate source')


def safe(p, base):
    q = p.resolve(strict=True)
    assert q.drive.upper() in ('D:', 'E:') and q.is_relative_to(base) and q!=base
    assert str(q).casefold()==str(p).casefold()
    assert not q.is_symlink() and not q.is_junction()
    return q


def record(p, base):
    safe(p, base)
    q = p.stat()
    return dict(path=str(p), bytes=q.st_size, allocated_bytes=allocated(p), mtime_ns=q.st_mtime_ns, inode=q.st_ino)


def reason(p):
    if str(p) in exact:
        return exact[str(p)]
    for base, text in keep_trees.items():
        if p.is_relative_to(base):
            return text
    parts = [s.lower() for s in p.parts]
    if any(s in ('.venv','site-packages') for s in parts):
        return 'Installed Python environment and test fixtures'
    if any(s in ('build','cache','pycache','__pycache__','.zig-cache','zig-cache','zig_global_cache','mplconfig','numba','_matlabprefs')
           or 'toolchain' in s for s in parts):
        return 'Compiler, build/runtime cache or MATLAB preferences'
    if any(s in ('config','configs') for s in parts):
        return 'Source configuration or runtime parameter asset'
    if any(s in ('em','thermal') or s.endswith('.aedtresults') for s in parts):
        return 'Current conditional electromagnetic/thermal model, fields and convergence evidence'
    if any(s in ('reports','evidence') for s in parts):
        return 'Small audit/summary evidence retained as historical records'
    return None


delete, keep, skipped, perroot = [], [], [], []
for base in roots:
    assert base.drive.upper() in ('D:','E:') and base.is_dir()
    assert not base.is_symlink() and not base.is_junction()
    n = b = 0
    for directory, dirs, files in os.walk(base, followlinks=False):
        here = Path(directory)
        safe_dirs = []
        for name in dirs:
            child = here/name
            if child.is_symlink() or child.is_junction():
                skipped.append(str(child))
            else:
                safe_dirs.append(name)
        dirs[:] = safe_dirs
        for name in files:
            p = here/name
            if p.is_symlink() or p.is_junction():
                skipped.append(str(p)); continue
            if p.suffix.lower() not in numeric:
                continue
            row = record(p, base)
            text = reason(p)
            if text:
                row['retention_reason'] = text
                keep.append(row)
            else:
                delete.append(row); n+=1; b+=row['allocated_bytes']
    perroot.append(dict(path=str(base), delete_files=n, delete_allocated_GiB=b/2**30))
shared_files = []
for base in shared:
    assert base.resolve(strict=True)==base and not base.is_symlink() and not base.is_junction()
    for directory, dirs, files in os.walk(base, followlinks=False):
        here = Path(directory)
        dirs[:] = [name for name in dirs if not (here/name).is_symlink() and not (here/name).is_junction()]
        for name in files:
            p = here/name
            if not p.is_symlink() and not p.is_junction():
                shared_files.append(record(p, base))
assert not set(q['path'] for q in delete)&set(q['path'] for q in keep)
assert not any(Path(q['path']).is_relative_to(latest) for q in delete)
plan = dict(utc=utc(), status='ENUMERATED_NO_DELETION',
            user_request='仿真数值数据只需要保留最新方向的，旧的也可以删掉，D盘共享原始工程、旧论文复现包及绘图资料也可以删掉',
            scheme_roots=[str(q) for q in roots], shared_directories=[str(p) for p in shared],
            numerical_suffixes=sorted(numeric), latest_round=str(latest), support_root=str(support),
            delete_numerical_files=delete, retained_numerical_files=keep,
            delete_shared_files=shared_files, skipped_reparse_points=skipped,
            retained_exact_files=exact, retained_trees={str(k):v for k,v in keep_trees.items()},
            per_root=sorted(perroot,key=lambda q:q['delete_allocated_GiB'],reverse=True),
            old_data_allocated_GiB=sum(q['allocated_bytes'] for q in delete)/2**30,
            shared_allocated_GiB=sum(q['allocated_bytes'] for q in shared_files)/2**30,
            retained_numerical_GiB=sum(q['allocated_bytes'] for q in keep)/2**30,
            no_new_experiments=True, C_project_writes=False,
            historical_raw_evidence_retired_by_user=True,
            historical_manifests_and_outcomes_not_rewritten=True)
write(ROOT/'evidence/latest_data_cleanup_plan_20261112_v2.json', plan)
print(json.dumps({k:plan[k] for k in ('status','old_data_allocated_GiB','shared_allocated_GiB','retained_numerical_GiB')},ensure_ascii=False))
print('NUMERICAL_DELETE',len(delete),'KEEP',len(keep),'SHARED_DELETE',len(shared_files))
print(json.dumps(plan['per_root'][:8],ensure_ascii=False))
