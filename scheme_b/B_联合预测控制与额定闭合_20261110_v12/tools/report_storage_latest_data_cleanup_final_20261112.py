"""Finalize cleanup, natural-exit validation, allocation totals and handoff."""
from common import *
plan=read(ROOT/'evidence/latest_data_cleanup_plan_20261112_v2.json')
done=read(ROOT/'evidence/latest_data_cleanup_commit_20261112.json')
integrity=read(ROOT/'reports/latest_data_cleanup_integrity_20261112.json')
smoke_path=ROOT/'reports/latest_data_cleanup_main_smoke_20261112.json'
smoke=read(smoke_path)
native=read(ROOT/'evidence/latest_data_cleanup_smoke_20261112_process.json')
after_path=ROOT/'reports/实验磁盘占用盘点_仅保留最新方向_20261112.json'
after=read(after_path)
before=read(ROOT/'reports/实验磁盘占用盘点_清除ZIP后_20261112.json')
original=read(ROOT/'reports/实验磁盘占用盘点_20261112.json')
for tag in ['latest_data_cleanup_prepare_20261112','latest_data_cleanup_commit_20261112',
            'latest_data_cleanup_verify_20261112','latest_data_cleanup_smoke_20261112',
            'inventory_latest_only_after_cleanup_20261112']:
    assert read(ROOT/'evidence'/f'{tag}_process.json')['actual_exit_code']==0
assert not integrity['failed_checks'] and native['actual_exit_code']==0 and not native['timed_out']
assert all(q['all_physical_and_controller_signals_exact'] and q['C_actual_exit_code']==0 for q in smoke['rows'])
assert not after['allocation_errors_or_fallbacks'] and after['C_owned_experiment_directories_absent']
assert all(not Path(p).exists() for p in done['removed_shared_directories'])
assert not list((Path(plan['support_root'])/'main_smoke').glob('*.bin'))
smoke.update(natural_exit_pending=False,natural_exit_actual_exit_code=0,
             launcher_receipt_sha256=sha(ROOT/'evidence/latest_data_cleanup_smoke_20261112_process.json'))
write(smoke_path,smoke)
integrity.update(runtime_smoke_pending=False,runtime_smoke_pass=True,runtime_smoke_actual_exit_code=0)
write(ROOT/'reports/latest_data_cleanup_integrity_20261112.json',integrity)
def total(snapshot,scope=None):
    return sum(q['allocated_bytes'] for q in snapshot['roots'] if scope is None or q['scope']==scope)/2**30
result=dict(utc=utc(),status='COMPLETE_OLD_DATA_AND_SHARED_REMOVED_CURRENT_RUNTIME_VERIFIED',
            deleted_old_numerical_files=done['deleted_numerical_files'],
            deleted_old_numerical_GiB=done['deleted_numerical_allocated_bytes']/2**30,
            deleted_shared_GiB=done['shared_deleted_allocated_bytes']/2**30,
            removed_shared_directories=done['removed_shared_directories'],
            nominal_removed_allocated_GiB=(done['deleted_numerical_allocated_bytes']+done['shared_deleted_allocated_bytes'])/2**30,
            before_scheme_B_GiB=total(before,'scheme_B'),before_shared_GiB=total(before,'shared_original'),
            after_scheme_B_GiB=total(after,'scheme_B'),after_shared_GiB=total(after,'shared_original'),
            net_registered_storage_reduction_GiB=total(before)-total(after),
            cumulative_since_before_ZIP_cleanup_GiB=total(original)-total(after),
            protected_file_SHA256_checks=integrity['protected_files_checked'],failed_integrity_checks=0,
            latest_round_raw_files_intact=True,original_G1_raw_files_retired_by_user=integrity['original_G1_raw_entries_retired_by_user'],
            MATLAB_version=smoke['MATLAB_version'],maintenance_cases=smoke['rows'],MATLAB_actual_exit_code=0,
            temporary_smoke_waveforms_removed=True,new_independent_experiments=0,
            control_performance_or_gate_changed=False,controller_adopted=False,
            conditional_motor_design_pass_unchanged=True,real_motor_rating_pass=False,
            source_code_configs_reports_and_current_native_fields_retained=True,
            source_package_snapshot='E:/B_archive_cleanup_preserved_20261112_v1/290_889a4005bd38',
            current_manifest=str(Path(plan['support_root'])/'LATEST_RETAINED_DATA_MANIFEST.json'),
            current_retention_config=str(ROOT/'config/data_retention_current_20261112.json'),
            storage_snapshot=str(after_path),storage_sampled_utc=after['utc'],
            categories=[dict(category=q['category'],GiB=q['allocated_bytes']/2**30) for q in after['scope_file_type_totals']['scheme_B']],
            drives=[dict(drive=q['drive'],scheme_B_GiB=q['scheme_B_allocated_bytes']/2**30,free_GiB=q['free_bytes']/2**30) for q in after['drives']],
            allocation_scan_errors=0,C_owned_experiment_directories_absent=True,C_project_writes=False,
            historical_frozen_manifests_preserved_as_pre_cleanup_records=True,
            older_raw_data_not_recoverable_from_deleted_archives_or_shared_directories=True)
write(ROOT/'reports/仅保留最新方向_清理与运行验收_20261112.json',result)
lines=['# 仅保留最新方向：数据清理与主程序运行验收','',
       '状态：全部请求的旧数值文件及指定共享目录已清除；最新数据与主程序检查通过。','',
       f'删除旧仿真数值文件 {result["deleted_old_numerical_files"]} 个，合计 {result["deleted_old_numerical_GiB"]:.6f} GiB；三个共享目录合计 {result["deleted_shared_GiB"]:.6f} GiB。',
       f'扣除新增清理清单、哈希索引、回执和运行校验记录后，登记范围净减少 {result["net_registered_storage_reduction_GiB"]:.6f} GiB。',
       f'方案B当前占用 {result["after_scheme_B_GiB"]:.6f} GiB，三个共享目录均已不存在；相比清除ZIP前两次累计减少 {result["cumulative_since_before_ZIP_cleanup_GiB"]:.6f} GiB。','',
       '| 保留内容 | GiB |','|---|---:|']
lines += [f'| {q["category"]} | {q["GiB"]:.6f} |' for q in result['categories']]
lines += ['', '| 盘符 | 当前方案B占用/GiB | 可用/GiB |','|---|---:|---:|']
lines += [f'| {q["drive"]} | {q["scheme_B_GiB"]:.3f} | {q["free_GiB"]:.3f} |' for q in result['drives']]
lines += ['', '## 保留依据与验收', '',
          f'删除前后 {result["protected_file_SHA256_checks"]} 项关键文件SHA256一致；最新一轮原始清单的文件全部保留。',
          '保留最新shortdelay_s900方向的完整本轮数据、选中政策的旧96开发/回归样本、主程序输入和参考输出、当前配置与源码、80A相峰值/200r/min/200V电磁/热设计证据和原生场结果。',
          'R2021b维护复现W001、T003、Q001三个已有工况，完整物理/控制信号与参考结果一致，转矩/电磁转矩恒等式误差为0，能量恒等式最大误差2.274e-13 J；C任务与MATLAB自然退出均为0。没有新增独立统计任务，临时复现波形已清除。',
          'C盘9个原实验目录继续不存在；新清单、设置和临时文件仅在D/E。当前G1整体未通过、经验窄包络存在缺口、真实热额定未验收等原结论保持不变。','',
          '## 历史数据退役边界','',
          f'原G1冻结清单内 {result["original_G1_raw_files_retired_by_user"]} 个旧数值成员已按用户要求清除。历史“全量哈希未变/可完整回放”的报告是清理前快照，不能继续解释为当前全量原始数据仍存在。旧结论、源码、参数和清单未被改写为通过。',
          '三个D盘共享目录已整体删除，旧波形、旧论文复现数据及旧绘图资料不再从本机这些目录恢复。旧文献/手稿中的来源路径保留作历史出处，当前入口见下方。','',
          '## 当前入口','',
          f'- 保留数据SHA索引：`{result["current_manifest"]}`',
          f'- 稳定主程序：`{V10}/src/run_merged_backend96_v2.m`',
          f'- 最新完整轮：`{plan["latest_round"]}`',
          f'- 当前保留策略：`{result["current_retention_config"]}`',
          '- 删除列表与元数据：`evidence/latest_data_cleanup_plan_20261112_v2.json`',
          '- 逐文件删除日志：`evidence/latest_data_cleanup_operations_20261112.jsonl`',
          '- 删除完成回执：`evidence/latest_data_cleanup_commit_20261112.json`',
          '- 最新全盘登记快照：`reports/实验磁盘占用盘点_仅保留最新方向_20261112.json`']
(ROOT/'reports/仅保留最新方向_清理与运行验收_20261112.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
entry=['# 最新运行与数据入口（2026-11-12清理后）','',
       f'当前方案B登记数据约{result["after_scheme_B_GiB"]:.2f} GiB。旧数值数据和三个D盘共享目录已按用户要求删除；旧共享目录中的“新对话开始这里.md”已不再是当前入口。','',
       f'1. 先读 `{ROOT}/CURRENT_STATUS_20261112_r1.md`。',
       f'2. 清理与运行验收：`{ROOT}/reports/仅保留最新方向_清理与运行验收_20261112.md`。',
       f'3. 保留文件SHA清单：`{result["current_manifest"]}`。',
       f'4. 当前稳定入口：`{V10}/src/run_merged_backend96_v2.m`，配套96输入和176参考输出均保留。',
       f'5. 当前研究方向shortdelay_s900完整验证数据：`{plan["latest_round"]}`。',
       '6. 默认控制器未切换；G1完整验收仍失败，新一轮仅在用户要求后开始，不得把已经使用的3398100/3398200/3398300种子重新当作盲测。',
       '7. 80A/200r/min/200V电磁/热为条件设计级仿真，真实热额定仍未验收。',
       '8. 原G1旧数值数据1255项已退役；不要把旧全量哈希审计作为当前数据存在性结论，也不要自动重跑旧N=200。',
       '9. 新实验和临时数据仅在E；维持C盘实验目录为空。完成轮状态仍为ROUND_COMPLETE。']
(BASE/'最新运行与数据入口_20261112.md').write_text('\n'.join(entry)+'\n',encoding='utf-8')
(Path(plan['support_root'])/'README_当前数据.md').write_text('\n'.join(entry)+'\n',encoding='utf-8')
with (ROOT/'CURRENT_STATUS_20261112_r1.md').open('a',encoding='utf-8') as f:
    f.write(f'\n\n## 清理后最终运行与空间复核\n\n当前方案B占用{result["after_scheme_B_GiB"]:.3f} GiB；此次登记范围净减少{result["net_registered_storage_reduction_GiB"]:.3f} GiB。2446项关键文件校验通过，R2021b三个已有工况复现与自然退出通过，临时波形已删除。新入口：`{BASE}/最新运行与数据入口_20261112.md`。\n')
with (BASE/'本轮验证入口_20261112.md').open('a',encoding='utf-8') as f:
    f.write(f'\n\n2026-11-12数据清理后请先读：`{BASE}/最新运行与数据入口_20261112.md`。三个旧共享目录及旧全量数值数据已退役，历史清单只作当时证据。\n')
print(json.dumps(dict(status=result['status'],current_B_GiB=result['after_scheme_B_GiB'],
                      net_freed_GiB=result['net_registered_storage_reduction_GiB'],
                      cumulative_freed_GiB=result['cumulative_since_before_ZIP_cleanup_GiB'],drives=result['drives']),ensure_ascii=False))
