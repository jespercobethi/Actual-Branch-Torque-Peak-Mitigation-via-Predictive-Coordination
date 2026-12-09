from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,hashlib,csv

base=Path(__file__).resolve().parent.parent
run=base/'runs/long_session_exit_v11_20261107'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
marker=base/'G0_ACCEPTANCE_DONE.json'
assert not marker.exists(),'Preserve an existing acceptance receipt'
source_contract=read(run/'evidence/final_acceptance_source_contract.json')
assert sha(Path(__file__).resolve())==source_contract['sha256'],'Final acceptance code differs from its pre-execution contract'
plan=read(run/'evidence/run_manifest.json')
gate=read(run/'evidence/LONG_SESSION_EXIT_GATE_DONE.json')
numerical=read(run/'evidence/NUMERICAL_SUBGATE_DONE.json')
exits=read(run/'evidence/exit_process_receipts.json')
assert gate['status']=='DECLARED_LONG_SESSION_NUMERICAL_AND_EXIT_GATE_PASS'
assert gate['manifest_id']==numerical['manifest_id']==plan['manifest_id']
assert gate['actual_exit_codes']==[0,0,0,1] and [x['exit_code'] for x in exits]==[0,0,0,1]
assert len(exits)==4 and all(not x['timeout'] and x['exit_code']==x['expected_exit_code'] for x in exits)
assert [x['name'] for x in exits]==['full_numerical_producer','readback_1','readback_2','expected_error']
assert not (run/'evidence/session_parent_failure.json').exists()
assert not (run/'evidence/NUMERICAL_SESSION_FAILED.json').exists()
assert numerical['trajectories']==176 and numerical['physical_array_checks']==2992 and numerical['controller_array_checks']==2816
assert numerical['all_signal_arrays_exact'] and numerical['non_diagnostic_metric_checks']==16544
assert numerical['non_diagnostic_metric_mismatches']==numerical['diagnostic_mismatches']==numerical['new_false_feasible']==0
assert numerical['reproduced_legacy_tight_false_feasible']==9974 and numerical['reproduced_legacy_raw_false_feasible']==840
assert numerical['controller_checks']==214 and numerical['window_audits']==104 and numerical['derived_all_passed']
assert sha(base/'docs/G0长会话退出验收协议_20261107.md')==plan['protocol_sha256']==gate['protocol_sha256']
for item in plan['verification_sources']:assert sha(base/item['path'])==item['sha256']
for item in plan['source_files']:assert sha(base/'work'/item['path'])==item['sha256']
for item in plan['run_files']:assert sha(run/item['path'])==item['sha256']
assert sha(run/'runner_scripts/long_session_exit_workload.m')==plan['session_script_sha256']
identity=plan['runtime_identity']
assert sha(Path(identity['matlab_executable']))==identity['matlab_executable_sha256']
assert sha(Path(identity['python_executable']))==identity['python_executable_sha256']
for item in identity['matlab_files']:assert sha(Path(identity['matlab_root'])/item['path'])==item['sha256']
for i in [1,2]:
    q=read(run/f'evidence/exit_gate_readback_{i}/part_01.json')
    assert q['trajectories']==176 and q['physical_checks']==2992 and q['controller_checks']==2816
    assert q['all_exact'] and q['diagnostic_mismatches']==q['new_false_feasible']==0
    assert q['corrected_tight_false_feasible']==9974 and q['corrected_raw_false_feasible']==840
    assert q['jvm_enabled'] is True and q['batch_startup_option_used'] is True
    assert Path(q['actual_matlab_root']).resolve()==Path(identity['matlab_root']).resolve()
    assert q['actual_matlab_version'].split()[0]==identity['version']
for session in exits:
    text=Path(session['log']).read_text(encoding='utf-8',errors='replace')
    assert "Unrecognized function or variable 'Settings'" not in text and '错误使用 exit' not in text
    if session['name']=='expected_error':assert 'G0_EXIT_GATE_EXPECTED_ERROR' in text
env=read(base/'environment/environment_status.json')
assert env['B05']['verified'] and env['B05']['independent_create_save_reopen_cycles']==3
targeted=[base/'evidence/core_unit_checks.json',base/'tools/test_runs/transactions/transaction_checks.json',base/'tools/test_runs_v4/preflight_checks.json',base/'evidence/portability_smoke_checks.json',base/'evidence/summary_integrity_checks.json',base/'evidence/bounded_runtime_checks.json',base/'evidence/direct_entry_checks.json',base/'evidence/streaming_hash_checks.json',base/'evidence/nojvm_runtime_checks.json',base/'tools/test_runs/runtime_binding_20261107_v8/runtime_binding_checks.json',base/'tests/task_exception_propagation_20261107/task_exception_checks.json',base/'tools/test_runs/resume_provenance_20261107/resume_provenance_checks.json']
test_count=0
for path in targeted:
    q=read(path);assert q['checks']==q['passed'];test_count+=q['checks']
assert test_count==65
original=base.parent/'week4_20261026_v1';original_count=0
for item in read(original/'evidence/frozen_execution_manifest.json')['files']:
    if item['path'].startswith(('matlab/','vendor/','dependency/')):
        assert sha(original/item['path'])==item['sha256'];original_count+=1
summary=read(run/'results/week4_summary.json')
groups={r['variant']:r for r in summary['groups'] if r['split']=='validation'}
decision=list(csv.DictReader((run/'results/predeclared_decision_gate.csv').open(encoding='utf-8-sig',newline='')))
assert all(r['pass_pilot_gate'].lower()=='false' for r in decision)
now=datetime.now(timezone.utc);local=now.astimezone(timezone(timedelta(hours=9)))
status=dict(status='G0_PASS',accepted_utc=now.isoformat(),accepted_date_jst=local.date().isoformat(),
            acceptance_scope='Declared original-MATLAB single-long-batch production and whole-data readback workflow only',
            manifest_id=plan['manifest_id'],run_root=str(run),matlab_root=identity['matlab_root'],matlab_version=identity['version'],
            required_and_actual_exit_codes=[0,0,0,1],all_declared_success_sessions_exited_zero=True,expected_logical_error_exited_one=True,
            trajectories=176,controller_checks=214,window_audits=104,physical_array_checks=2992,controller_array_checks=2816,
            all_signal_arrays_exact=True,non_diagnostic_metric_checks=16544,non_diagnostic_metric_mismatches=0,
            diagnostic_mismatches=0,old_false_tight_feasible_corrected=9974,old_false_raw_feasible_corrected=840,new_false_feasible=0,
            targeted_check_types=65,independent_whole_data_readback_sessions=2,
            original_frozen_source_files_unchanged=original_count,producer_and_acceptance_hashes_match=True,
            declared_numerical_gate_unchanged=True,actual_process_exit_receipts_saved=True,
            legacy_short_process_route_supported=False,legacy_native_failures_preserved=True,native_vendor_initial_corruption_point_identified=False,
            arbitrary_matlab_gui_or_exit_modes_certified=False,
            G1_performance_improved=False,electromagnetic_geometry_complete=False,real_ansys_motor_complete=False,thermal_rating_complete=False)
report=f'''# G0验收报告：声明的长会话生产入口

**G0在本报告声明的长会话生产与复核入口下通过验收。** 本次不是把退出未评估的数值子验收改名：新的独立数据、全量复核和真实退出证据均已完成。

验收时间：{local.strftime('%Y-%m-%d %H:%M:%S JST')}。运行目录`{run}`，manifest`{plan['manifest_id']}`。原MATLAB为`{identity['matlab_root']}`、`{identity['version']}`。

## 通过的条件

| 条件 | 本轮实测 |
|---|---|
| 全新数值生产 | 176轨迹、214控制器检查、104窗口及派生输出完成 |
| 独立Python精确比较 | 2992物理数组、2816控制数组全部一致 |
| 原非计时非诊断字段 | 16544项，差异0 |
| 诊断更正 | 9974/840旧错误可行标记正确标识，新误报0 |
| 全量生产会话自然退出 | 实际OS退出码0 |
| 独立全量MATLAB只读复核1 | 176对、2992/2816数组及诊断通过，实际退出0 |
| 独立全量MATLAB只读复核2 | 同样完整核对通过，实际退出0 |
| 故意异常传播 | 指定异常文本存在，实际退出1 |
| 针对性检查 | 65类通过，重复执行不叠加 |
| 源码/配置/运行库/协议 | 封存哈希一致，原冻结源码{original_count}份未变 |

协议`docs/G0长会话退出验收协议_20261107.md`在运行前封存。实际退出序列[0,0,0,1]来自父进程持有的OS进程对象，已保存WaitForExit/ExitCode回执；不是依据无dump、完成文件或用户描述补认。主生产采用-batch自然返回，未用强杀或强改返回码。审计失败、非零退出、超时或缺失证据均会阻止通过标记。

## 软件修复

B01最终指令预测诊断、B03配置/校准绑定、B04向量/总量及未知介入记录、B19原子提交/恢复与派生内容核对已得到完整数值支持。B02运行身份、路径和错误传播已补齐；run_week4_batch同一坏cfg注入，改前退出0、改后退出1，均无伪MAT/DONE。恢复来源审计区分新积分、既有提交哈希复核与完整MAT恢复，拒绝仅同步改DONE来掩盖旧数据变更。

B06/B20的可用生产入口现限定为：原R2021b、JVM启用、独立英文偏好目录、一个完整长会话生产，随后全量独立读取与自然退出验收。B05只关闭空ANSYS工程保存/归档/恢复路径，不关闭真实电机/场求解。

## 必须保留的边界

旧短进程路线曾发生0xC0000374及0xC0000005，所有日志、数据和转储依据保留。本报告不宣称厂商初始内存破坏点已定位，亦不证明旧短进程、任意GUI或任意MATLAB退出方式都可靠。那些入口不是本次G0通过后支持的生产路线。

此前常驻v10只通过数值子门槛，因为退出码没有保存，仍保留原full_G0_pass=false；本轮重新生成数据并捕获退出，不补写旧轮为成功。模型、控制、任务、种子、校准及精确数值门槛未因验收而调整。

## 控制性能与后续

物理及控制数组与冻结版完全相同，综合控制性能没有改善。验证集基线平均峰值{groups['window_cost']['mean_tau_peak_Nm']/1000:.6f}kN·m、角度RMSE{groups['window_cost']['mean_angle_rmse_deg']:.6f}°；完整治理分别为{groups['govern_full']['mean_tau_peak_Nm']/1000:.6f}kN·m和{groups['govern_full']['mean_angle_rmse_deg']:.6f}°。重载4组峰值增加10.830522%，所有候选仍未通过原综合降峰门槛。

本次G0通过不代表G1性能、电磁几何、真实ANSYS电机/场求解或热额定完成。那些目标保持待实施。

原始新数据在本轮results；数值独立审计diagnostics_20261107/long_session_exit_audit；4个实际退出回执为本轮evidence/exit_process_receipts.json。支持入口tools/run_long_session_exit_gate.ps1；旧短进程驱动仅保留作诊断与历史，不作为已通过入口。
'''
report_path=base/'reports/G0验收报告_长会话入口_20261107.md'
report_path.write_text(report,encoding='utf-8')
tracker=read(base/'01_缺陷状态更新.json')
for issue in tracker['issues']:
    if issue['id'] in ['B01','B02','B03','B04','B06','B19','B20']:
        issue.update(status='PASS_DECLARED_LONG_SESSION_WORKFLOW',verified_fix=True,
                     verification_scope=status['acceptance_scope'],evidence='reports/G0验收报告_长会话入口_20261107.md')
    if issue['id']=='B05':issue.update(status='G0_PATH_PASS_REAL_MOTOR_PENDING',verified_fix=True)
tracker.update(status='G0_PASS_DECLARED_LONG_SESSION_WORKFLOW_OTHER_GATES_PENDING',full_G0_pass=True,legacy_short_process_route_supported=False)
(base/'01_缺陷状态更新.json').write_text(json.dumps(tracker,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'00_从这里开始.md').write_text('''# G0验收入口

**G0已在声明的长会话生产/复核入口下通过验收。旧短进程退出路线仍不支持。**

[验收报告](reports/G0验收报告_长会话入口_20261107.md) · [机器回执](G0_ACCEPTANCE_DONE.json) · [退出协议](docs/G0长会话退出验收协议_20261107.md)

176新轨迹、214检查、104窗口、2992/2816数组精确核对通过；1个完整生产与2个全量只读会话真实退出0，故意异常退出1。原失败均保留。控制性能、电磁/热设计及真实电机验证不因此完成。
''',encoding='utf-8')
artifacts=['reports/G0验收报告_长会话入口_20261107.md','01_缺陷状态更新.json','00_从这里开始.md']
status['accepted_artifact_hashes']={name:sha(base/name) for name in artifacts}
status['accepted_run_evidence_hashes']={name:sha(run/name) for name in ['evidence/LONG_SESSION_EXIT_GATE_DONE.json','evidence/NUMERICAL_SUBGATE_DONE.json','evidence/exit_process_receipts.json','evidence/run_manifest.json']}
temp=base/'G0_ACCEPTANCE_DONE.partial.json';temp.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(marker)
print(json.dumps(dict(status='G0_PASS',scope=status['acceptance_scope'],exit_codes=[0,0,0,1],targeted_checks=65),ensure_ascii=True))
