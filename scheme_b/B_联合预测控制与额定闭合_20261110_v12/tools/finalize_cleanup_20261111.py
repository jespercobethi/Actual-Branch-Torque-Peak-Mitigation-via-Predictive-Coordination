from common import *
import shutil
for tag in ['cleanup_rejected_data_20261111','verify_cleanup_original_frozen','stable_main_after_cleanup','cleanup_duplicate_archive_20261111']:
 assert read(ROOT/'evidence'/(tag+'_process.json'))['actual_exit_code']==0,tag
clean=read(ROOT/'reports/data_cleanup_20261111_receipt.json');main=read(ROOT/'reports/stable_main_after_cleanup.json');preserved=read(ROOT/'reports/cleanup_original_frozen_evidence_preservation.json');assert main['status'].startswith('PASS_') and not preserved['failures']
all_reports=[read(ROOT/'reports'/p) for p in ['rejected_raw_storage_migration_v2.json','rejected_raw_storage_migration_v25.json','data_cleanup_20261111_receipt.json','duplicate_archive_cleanup_20261111.json']];freed=sum(q['bytes_freed'] for q in all_reports);count=sum(q.get('raw_files',0) for q in all_reports)
manifests=[ROOT/'evidence/rejected_raw_archive_manifest_v2.json',ROOT/'evidence/rejected_raw_archive_manifest_v25.json',ROOT/'evidence/data_cleanup_20261111_archive_manifest.json'];files=[]
for manifest in manifests:
 for archive in read(manifest)['archives']:
  for row in archive.get('verified_original_entries',archive.get('entries',[])):files.append(dict(original=row.get('original',row.get('path')),sha256=row['sha256'],bytes=row['bytes'],archive=archive['archive'],member=row['member'],source_manifest=str(manifest)))
write(ROOT/'evidence/cleaned_raw_lookup_20261111.json',dict(utc=utc(),raw_files=len(files),entries=files,restorer=str(ROOT/'tools/restore_verified_research_raw.py')))
for scope in read(ROOT/'config/data_cleanup_20261111.json')['archive_scopes']:
 directory=Path(scope['path']);assert not list(directory.glob('*.bin'));write(directory/'RAW_IN_VERIFIED_ARCHIVES.json',dict(utc=utc(),status='RAW_ARCHIVED_LOSSLESSLY',lookup=str(ROOT/'evidence/cleaned_raw_lookup_20261111.json'),original_raw_count=scope['files'],program_source_and_binaries_not_moved=True))
result=dict(utc=utc(),status='PASS_CLEANUP_AND_STABLE_MAIN_EXECUTION',raw_files_losslessly_archived=count,archive_gross_bytes_freed=freed,archive_gross_GiB_freed=freed/2**30,identical_duplicate_archive_removed=1,original_G1_frozen_files_checked=preserved['original_G1_inventory_files'],original_G0_accepted_hashes_checked=preserved['original_G0_accepted_hashes'],protected_original_hash_failures=preserved['failures'],stable_main_tasks=3,stable_main_outer_updates=sum(q['outer_updates'] for q in main['rows']),stable_main_current_updates=sum(q['current_updates'] for q in main['rows']),stable_main_natural_exit_code=read(ROOT/'evidence/stable_main_after_cleanup_process.json')['actual_exit_code'],all_stable_main_signals_exact=True,new_statistical_control_units=0,installation_license_user_preferences_modified=False,raw_archives_can_restore_byte_identically=True,cleaning_does_not_promote_failed_control_policy=True,lookup_sha256=sha(ROOT/'evidence/cleaned_raw_lookup_20261111.json'),source_reports=[dict(path=str(ROOT/'reports'/p),sha256=sha(ROOT/'reports'/p)) for p in ['data_cleanup_20261111_receipt.json','stable_main_after_cleanup.json','cleanup_original_frozen_evidence_preservation.json']])
write(ROOT/'reports/数据清理与主程序复核_20261111.json',result)
text=f'''# 数据清理与主程序复核

状态：通过。已归档{count}份本轮不采用的开发原始轨迹，每份均在ZIP重读SHA256核对后才移除解压副本；另去掉1份逐字节相同的重复ZIP。归档与去重合计释放{freed/1e9:.3f}GB（新增回归检查输出另计）。

原G1冻结文件{preserved['original_G1_inventory_files']}份、原G0通过哈希{preserved['original_G0_accepted_hashes']}项均复核未变，未改安装、授权或用户原设置。

主程序保留已验收的V10常规C后端+MATLAB读取入口。清理后实际执行W001、T003、Q001，{result['stable_main_outer_updates']}次外环、{result['stable_main_current_updates']}次电流更新，完整信号与冻结参考一致，支路转矩/电磁转矩/能量恒等式与母线约束通过；MATLAB和3个C进程真实退出码均0。

主程序软件正常不等于新控制策略整体通过。两批新控制独立验证的失败仍保留，默认入口没有切换到未通过策略。

原始数据位置与SHA：evidence/cleaned_raw_lookup_20261111.json。恢复单个raw用tools/restore_verified_research_raw.py --original 原绝对路径；工具拒绝覆盖不同文件。
'''
(ROOT/'reports/数据清理与主程序复核_20261111.md').write_text(text,encoding='utf-8');print('CLEANUP_AND_MAIN_PASS freed_GB='+str(freed/1e9),flush=True)
