from common import *
from storage_no_C import *
move=read(ROOT/'reports/C盘实验目录迁移与清除_20261111.json');assert move['all_C_source_directories_absent'] and move['all_destination_file_SHA256_verified'];assert all(not Path(p).exists() for p in move['source_directories'])
for tag in ['migrate_owned_C_to_E_20261111','audit_relocated_research_backend','stable_main_after_relocation','restore_lookup_after_migration']:assert read(ROOT/'evidence'/(tag+'_process.json'))['actual_exit_code']==0
cfg=storage_config();result=dict(utc=utc(),status='PASS_C_CLEARED_AND_E_RUNTIME_VERIFIED',moved_files=move['total_files'],moved_logical_bytes=move['logical_bytes_removed_from_C'],removed_C_directories=len(move['source_directories']),destination_root=cfg['work_root'],C_originals_absent=True,C_junctions_created=False,stable_main_three_cases_natural_exit_zero=True,research_backend_exact_after_move=True,archive_restore_redirects_to_E=True,future_work_root=cfg['future_work_root'],temporary_root=cfg['temp_root'],source_reports=[dict(path=str(ROOT/'reports'/p),sha256=sha(ROOT/'reports'/p)) for p in ['C盘实验目录迁移与清除_20261111.json','stable_main_after_relocation.json','迁移后实验后端复核_20261111.json']],policy_or_physics_relabelled_as_pass=False)
write(ROOT/'reports/C盘清除与E盘运行验收_20261111.json',result)
text=f'''# C盘实验目录已清除，工作数据迁入E盘

本轮生成的9个C盘实验目录已迁移并清除，共{move['total_files']}个文件、{move['logical_bytes_removed_from_C']/1e9:.3f}GB。每个文件在E盘SHA256核对一致后才删除C盘源文件；没有在C盘留下联接。

当前数据根目录：`{cfg['work_root']}`。

后续实验目录：`{cfg['future_work_root']}`；临时目录：`{cfg['temp_root']}`。使用tools/run_python_noC.ps1、run_matlab_noC.ps1；新程序用storage_no_C.work_directory建立目录。

迁移后主程序W001/T003/Q001均真实退出0，信号与冻结参考一致；实验后端在E盘复跑与迁移前物理量/动作一致。冻结历史JSON保留原C路径作为来源记录，当前定位通过config/active_storage_no_C_20261111.json映射到E，原始数据恢复工具也只恢复到D/E。

迁移不改变控制性能结论：两批独立G1验证的非退化失败仍保留，尚未将新控制候选设为正式主程序。条件性电磁/热设计证书_v3通过范围不变。
'''
(ROOT/'reports/C盘清除与E盘运行验收_20261111.md').write_text(text,encoding='utf-8');print('NO_C_STORAGE_AND_E_RUNTIME_FINAL_PASS',flush=True)
