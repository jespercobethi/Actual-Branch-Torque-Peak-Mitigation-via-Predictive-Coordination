"""Attach the final allocation rescan to the completed cleanup receipt."""
from common import *
before = read(ROOT/'reports/实验磁盘占用盘点_20261112.json')
after = read(ROOT/'reports/实验磁盘占用盘点_清除ZIP后_20261112.json')
report_path = ROOT/'reports/全部项目ZIP清理与完整性复核_20261112.json'
report = read(report_path)
assert report['status'] == 'PASS_ARCHIVE_REMOVAL_AND_RETAINED_EVIDENCE'
assert not after['allocation_errors_or_fallbacks']
for tag in ['archive_cleanup_prepare_20261112', 'archive_cleanup_commit_20261112',
            'archive_cleanup_verify_20261112', 'inventory_after_archive_cleanup_20261112',
            'audit_storage_restore_guard_20261112']:
    assert read(ROOT/'evidence'/f'{tag}_process.json')['actual_exit_code'] == 0
first = sum(q['allocated_bytes'] for q in before['roots'] if q['scope'] == 'scheme_B')
last = sum(q['allocated_bytes'] for q in after['roots'] if q['scope'] == 'scheme_B')
report['final_allocation_rescan'] = dict(
    sampled_utc=after['utc'], before_scheme_B_GiB=first/2**30,
    after_scheme_B_GiB=last/2**30, measured_net_reduction_GiB=(first-last)/2**30,
    includes_new_preserved_files_and_cleanup_ledgers=True, allocation_scan_errors=0,
    drives=[dict(drive=q['drive'], scheme_B_GiB=q['scheme_B_allocated_bytes']/2**30,
                 free_GiB=q['free_bytes']/2**30) for q in after['drives']],
    unmodified_shared_original_GiB=sum(q['allocated_bytes'] for q in after['roots'] if q['scope']=='shared_original')/2**30)
report['restore_guard'] = read(ROOT/'evidence/archive_cleanup_restore_guard_20261112.json')
write(report_path, report)
md = ROOT/'reports/全部项目ZIP清理与完整性复核_20261112.md'
lines = ['', '## 最终全目录分配量复测', '',
         f'方案B全部登记目录由 {first/2**30:.6f} GiB 降至 {last/2**30:.6f} GiB，实际净减少 {(first-last)/2**30:.6f} GiB。此数字包含新保留内容、逐成员索引、删除回执等新增文件的开销；因此略低于仅扣除唯一内容后的95.441844 GiB。',
         '', '| 盘符 | 方案B占用/GiB | 可用/GiB |', '|---|---:|---:|']
for q in report['final_allocation_rescan']['drives']:
    lines.append(f'| {q["drive"]} | {q["scheme_B_GiB"]:.3f} | {q["free_GiB"]:.3f} |')
lines += ['', '共享原始工程另约46.897 GiB，未纳入此次删除。归档恢复入口已经适配为明确提示“按用户要求已清除”，不会误写C盘或自动重建归档。']
with md.open('a', encoding='utf-8') as out:
    out.write('\n'.join(lines)+'\n')
print(json.dumps(report['final_allocation_rescan'], ensure_ascii=False))
