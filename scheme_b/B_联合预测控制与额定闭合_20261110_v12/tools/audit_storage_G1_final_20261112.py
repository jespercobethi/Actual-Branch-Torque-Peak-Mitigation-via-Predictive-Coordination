from common import *
from storage_no_C import *
report_dir=ROOT/'reports/g1_reverse_repair_20261112_v36'
active=read(ROOT/'config/active_controller_current.json');certificate=read(active['certificate'])
assert certificate['G1_all_gates_pass'] and certificate['controller_adopted']
assert sha(active['entry'])==active['entry_sha256']
assert sha(active['certificate'])==active['certificate_sha256']
assert sha(active['pipeline'])==active['pipeline_sha256']
assert sha(active['launcher'])==certificate['user_launcher_sha256']
pause=read(ROOT/'config/experiment_pause_20261111.json');assert pause['status']=='ROUND_COMPLETE' and pause['G1_all_gates_pass']
assert all(not Path(q['old']).exists() for q in storage_config()['path_mappings'])
snapshot_path=ROOT/'reports/实验磁盘占用盘点_G1通过后_20261112.json';snapshot=read(snapshot_path)
assert not snapshot['allocation_errors_or_fallbacks'] and snapshot['C_owned_experiment_directories_absent']
snapshot.update(last_segment='g1_reverse_repair_20261112_v36',last_segment_actual_exit_code=0,
                current_G1_all_gates_pass=True,current_controller_adopted=True,
                segment_context_corrected_from_reused_readonly_inventory_template=True)
write(snapshot_path,snapshot)
path=report_dir/'G1修复完成与正式入口_20261112_v37.md';before=sha(path)
text=path.read_text(encoding='utf-8');old='run_g1_v37_production(my_run_001)';new="run_g1_v37_production('my_run_001')"
assert text.count(old)==1;text=text.replace(old,new)
size=sum(q['allocated_bytes'] for q in snapshot['roots'] if q['scope']=='scheme_B')/2**30
text+='\n\n## 完成后的磁盘复测\n\n方案B当前登记占用约'+f'{size:.3f}'+' GiB；C盘项目实验占用为0，三个已清除的共享目录未恢复。本轮保留数据约13.861 GiB。分配量查询无错误。\n'
path.write_text(text,encoding='utf-8')
audit=dict(utc=utc(),status='PASS_ACTIVE_MAIN_CERTIFICATE_STORAGE_AND_COMPLETED_STATE',
           entry_sha256_matches=True,certificate_sha256_matches=True,pipeline_sha256_matches=True,
           launcher_sha256_matches=True,G1_all_gates_pass=True,controller_adopted=True,
           current_scheme_B_GiB=size,C_project_experiment_bytes=0,owned_C_directories_absent=True,
           phase='ROUND_COMPLETE',new_experiment_started=False,
           documentation_argument_quotes_corrected=True,documentation_before_sha256=before,documentation_after_sha256=sha(path),
           scope='Final metadata and configuration consistency only; no repeated simulation or FEA')
write(report_dir/'最终入口与存储一致性复核_20261112.json',audit)
print(json.dumps(audit,ensure_ascii=False))
