from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,csv,hashlib,zipfile,difflib,sys

base=Path(__file__).resolve().parent.parent
run=base/'runs/numerical_session_v10_20261107'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
receipt=read(run/'evidence/NUMERICAL_SUBGATE_DONE.json')
assert receipt['status']=='NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN' and not receipt['full_G0_pass']
assert receipt['trajectories']==176 and receipt['all_signal_arrays_exact']
assert receipt['physical_array_checks']==2992 and receipt['controller_array_checks']==2816
assert receipt['non_diagnostic_metric_mismatches']==receipt['diagnostic_mismatches']==receipt['new_false_feasible']==0
assert receipt['derived_all_passed'] and receipt['derived_checks']==1205
assert not (base/'G0_ACCEPTANCE_DONE.json').exists()
manifest=read(run/'evidence/run_manifest.json')
for item in manifest['source_files']:assert sha(base/'work'/item['path'])==item['sha256']
for item in manifest['run_files']:assert sha(run/item['path'])==item['sha256']
original=base.parent/'week4_20261026_v1'
frozen=read(original/'evidence/frozen_execution_manifest.json')
frozen_checked=0
for item in frozen['files']:
    if item['path'].startswith(('matlab/','vendor/','dependency/')):
        assert sha(original/item['path'])==item['sha256'];frozen_checked+=1

summary=read(run/'results/week4_summary.json')
groups={row['variant']:row for row in summary['groups'] if row['split']=='validation'}
metrics=list(csv.DictReader((run/'results/all_metrics.csv').open(encoding='utf-8-sig',newline='')))
gate=list(csv.DictReader((run/'results/predeclared_decision_gate.csv').open(encoding='utf-8-sig',newline='')))
completion={}
for variant in groups:
    rows=[row for row in metrics if row['split']=='validation' and row['variant']==variant]
    completion[variant]=sum(float(row['completion_observed']) for row in rows)
guard_rows=[row for row in metrics if row['split']=='validation' and row['variant'].startswith('guard')]
guard_vector=sum(float(row['vector_intervened_updates']) for row in guard_rows)
guard_unknown=sum(float(row['vector_intervention_unknown_updates']) for row in guard_rows)
assert guard_vector==guard_unknown==0 and not any(row['pass_pilot_gate'].lower()=='true' for row in gate)
checks=[base/'evidence/core_unit_checks.json',base/'tools/test_runs/transactions/transaction_checks.json',base/'tools/test_runs_v4/preflight_checks.json',
        base/'evidence/portability_smoke_checks.json',base/'evidence/summary_integrity_checks.json',base/'evidence/bounded_runtime_checks.json',
        base/'evidence/direct_entry_checks.json',base/'evidence/streaming_hash_checks.json',base/'evidence/nojvm_runtime_checks.json',
        base/'tools/test_runs/runtime_binding_20261107_v8/runtime_binding_checks.json',base/'tests/task_exception_propagation_20261107/task_exception_checks.json',
        base/'tools/test_runs/resume_provenance_20261107/resume_provenance_checks.json']
total=0
for path in checks:
    q=read(path);assert q['passed']==q['checks'];total+=q['checks']
assert total==65
verified=dict(status='NUMERICAL_DELIVERY_VERIFIED_OVERALL_G0_OPEN',full_G0_pass=False,numerical_receipt_sha256=sha(run/'evidence/NUMERICAL_SUBGATE_DONE.json'),
              targeted_check_types=65,original_frozen_source_files_verified=frozen_checked,original_sources_unchanged=True,
              producer_source_and_config_hashes_verified=True,guard_validation_vector_interventions=guard_vector,guard_vector_unknown=guard_unknown,
              no_method_passed_predeclared_performance_gate=True,process_exit_stability_verified=False,
              electromagnetic_geometry_completed=False,thermal_rating_completed=False,real_ansys_motor_completed=False,
              verified_utc=datetime.now(timezone.utc).isoformat())
(base/'evidence/numerical_delivery_integrity.json').write_text(json.dumps(verified,ensure_ascii=False,indent=2),encoding='utf-8')
source_manifest=[dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted((base/'work').rglob('*')) if p.is_file()]
(base/'evidence/numerical_release_source_manifest_20261107.json').write_text(json.dumps(source_manifest,ensure_ascii=False,indent=2),encoding='utf-8')
patches=[]
for path in sorted((base/'work/matlab').rglob('*.m')):
    rel=path.relative_to(base/'work');prior=original/rel
    if not prior.exists() or sha(prior)!=sha(path):
        old=prior.read_text(encoding='utf-8-sig') if prior.exists() else ''
        patches.append(''.join(difflib.unified_diff(old.splitlines(True),path.read_text(encoding='utf-8-sig').splitlines(True),fromfile='frozen/'+rel.as_posix(),tofile='repaired/'+rel.as_posix())))
(base/'evidence/G0_numerical_repair_changes_20261107.patch').write_text('\n'.join(patches),encoding='utf-8')
rows=[]
for variant in ['window_cost','govern_full','guard_static','guard_global','guard_context_nomonitor','guard_context']:
    q=groups[variant]
    rows.append(f"| {variant} | {q['mean_tau_peak_Nm']/1000:.6f} | {q['mean_angle_rmse_deg']:.6f} | {int(completion[variant])}/16 | {int(q['sum_legacy_software_failure'])} |")
completed=datetime.fromisoformat(receipt['completed_utc']).astimezone(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M:%S JST')
report=f'''# G0完整数值复验报告：退出门槛未关闭

**本轮使用原MATLAB R2021b完成了完整数值复验；G0整体仍未通过，MATLAB原生退出缺陷保持开放。**

## 数值复验结论

数值子验收完成于{completed}。新目录为`runs/numerical_session_v10_20261107`，manifest为`{manifest['manifest_id']}`。采用一个常驻原E:/matlab会话、JVM启用和专用英文偏好目录，生产阶段没有自动退出。全部176条新积分从该目录独立生成，未调任务、种子、物理/控制参数或校准，也未拼接前轮与探针数据。

| 项目 | 结果 |
|---|---:|
| 新积分轨迹 | 176/176 |
| 控制器检查 | 214/214 |
| 窗口审计 | 104/104 |
| 物理数组精确比较 | 2992项，全一致 |
| 控制中间量数组精确比较 | 2816项，全一致 |
| 非计时、非诊断原字段 | 16544项，差异0 |
| 原始预测独立诊断核对 | 差异0、新错误可行标记0 |
| 旧guard收紧/裸界错误可行标记 | 9974/840均按正确口径标识 |
| 有依据的诊断指标更正 | 379个字段值 |
| 派生输出独立检查 | 1205项通过 |
| 针对性检查类型 | 65项，重复执行不累加 |

Python独立读取全部新旧原始MAT数组并逐值比较，另核对每个MAT/CSV/DONE身份与哈希、汇总内容、任务数及窗口数据。生产源码和配置仍与封存快照相同；原冻结项目{frozen_checked}份源码文件也通过原哈希核对。进程退出不是这些数学/数据核对的替代条件，也不能由这些结果反推退出可靠。

## 修复内容及口径

- 最终下发指令确定后重算名义预测裸界、经验收紧界及其满足情况，单独记录是否执行约束；名义预测检查不能解释为实际支路转矩保证。
- 配置规则、节点和冻结校准数据统一绑定，改规则或字节后拒绝静默沿用旧校准。
- 向量介入与总量介入分开，完整治理缺少同状态向量基线时明确标未知；不把未知写成已知无介入。
- 源码/配置、MATLAB/Python、启动/JVM/偏好目录策略和运行身份绑定；半成品MAT可恢复派生文件，损坏/缺失/FAILED拒绝静默跳过。
- 新发现的任务异常传播缺陷已修复：同一坏配置注入，旧版写FAILED后退出0，新版保留FAILED并退出1；两者均无MAT/DONE。窗口审计原本已有rethrow。
- 合法中断恢复的来源检查已补充：重新积分、既有提交字节复核和完整MAT恢复分别登记。更改旧MAT并同步改DONE仍会因中断前哈希不符被拒绝。该检查不降低精确数值门槛。

65类针对性检查包括原49项、11项运行身份/偏好/启动/JVM拒绝、2项任务异常传播前后对测和3项恢复来源检查；部分原故障注入证据来自旧启动路线。当前核心13项、LP/QP和故意异常已在声明的环境下复核，实际完整数值生产由本轮176条证明。B05的3轮ANSYS证据仅是空设计保存/归档/恢复，不是电机或场求解。

## 综合性能没有改善

全部物理和控制数组与冻结版一致，软件修复没有改变控制性能。以下为本轮验证集16组结果，完成数采用原completion_observed字段，失败数采用原legacy_software_failure字段。

| 方法 | 平均实际支路峰值/kN·m | 原始参考角度RMSE/° | 观测完成数 | 原失败数 |
|---|---:|---:|---:|---:|
'''+ '\n'.join(rows)+f'''

完整治理在重载4组中的平均峰值“降幅”为-10.830522%，即增加10.830522%；仍伴随跟踪与完成情况恶化。四种guard在验证集中实质向量介入数和未知向量计数均为0，与基线相同。全部候选仍未通过预先声明的综合降峰门槛，不能把诊断更正或软件可追溯性收益写成控制效果提升。

## 退出稳定性仍未关闭

此前分批、直接命令、无JVM、临时偏好目录及受控退出均未证明短进程整批可靠。v7在26条后堆异常；三份堆转储的DeclarativeServices1.dll模块相对地址序列一致，但无私有PDB，最初破坏点未定位，不能把所有原生异常断言为同因。

v9先发生用户确认的手动关闭，原日志与23份提交、1份完整未提交MAT均归档核验；获准恢复后，只读校验旧数据再发生0xC0000005。新的文本栈位于OrderedWorkQ的libxml2/HTTP/Add-On路径。此后没有把失败进程、强杀或缺失回执计为成功。

本轮常驻会话在全部计算/汇总返回后没有由生产程序自动退出，因而**没有评估退出码稳定性，不能补认“正常退出0”**。验收时当前Matlab进程是否仍在也不能替代已保存的退出证据。`NUMERICAL_SUBGATE_DONE.json`明确full_G0_pass=false；根目录不存在G0_ACCEPTANCE_DONE.json。原门槛不因常驻方案而被悄悄改写。

额外Update7曾成功安装但许可检出失败，当前未发现该额外目录。本轮数值证据完全来自现有E:/matlab，不依赖其激活；MATLAB原生服务/退出故障仍需独立的官方运行环境修复与复验闭合。

## 仍待完成

1. B06/B20：关闭原生退出可靠性缺陷；验证真实退出码、异常传播和再启动后复现。仅小样本成功不能替代整批环境验收。
2. G1：按冻结门槛开发有效降峰方法，重新评价跟踪、完成时间/完成率、峰值、电流及失败边界。
3. 电磁几何、材料/绕组/网格、真实ANSYS电机建模与场求解、热额定仍未完成。软件/重放/空工程不作为工程验证。

## 使用与证据

- 当前可信边界见本报告、`G0_PARTIAL_STATUS.json`及`runs/numerical_session_v10_20261107/evidence/NUMERICAL_SUBGATE_DONE.json`。
- 原始176条轨迹和104窗口MAT/CSV保留在该目录的results；独立比较在diagnostics_20261107/persistent_numerical_audit。
- 生产入口tools/run_persistent_numerical.ps1，源码work。下一次复现必须新建输出与偏好目录，保留源码/任务/参数哈希；当前入口是数值替代流程，不是退出缺陷修复证书。
- 轻量交付包含源码、配置、指标、日志、哈希及独立审计，不含大体积原始结果MAT、MATLAB安装备份、许可证、原始崩溃dump或分析虚拟环境。
'''
(base/'reports/G0完整数值复验报告_退出门槛未关闭_20261107.md').write_text(report,encoding='utf-8')
state=read(base/'G0_PARTIAL_STATUS.json')
state.update(status='NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN',full_G0_pass=False,numerical_subgate=receipt,
             committed_trajectories=176,committed_window_audits=104,unit_or_fault_tests_passed=65,
             native_process_exit_gate_closed=False,process_exit_stability_assessed=False,
             current_runtime='E:/matlab R2021b 9.11.0.1769968',checked_utc=datetime.now(timezone.utc).isoformat(),
             current_matlab_process_running=False,exit_code_of_persistent_session_recorded=False,
             latest_report='reports/G0完整数值复验报告_退出门槛未关闭_20261107.md',
             next_step='Officially resolve and independently validate the native exit gate; retain the completed numerical evidence and original performance gate')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
tracker=read(base/'01_缺陷状态更新.json')
for issue in tracker['issues']:
    if issue['id'] in ['B01','B02','B03','B04','B19']:
        issue.update(status='FULL_NUMERICAL_SUBGATE_VERIFIED_NATIVE_EXIT_GATE_OPEN',verified_fix=True,
                     verification_scope='Code/numerical/data checks only; not overall G0 or arbitrary native process reliability',evidence='reports/G0完整数值复验报告_退出门槛未关闭_20261107.md')
    elif issue['id']=='B06':issue.update(status='INITIALIZATION_WORKAROUND_VERIFIED_NATIVE_EXIT_OPEN',verified_fix=False)
    elif issue['id']=='B20':issue.update(status='OPEN_NATIVE_HEAP_AND_ACCESS_VIOLATION_EXIT_GATE',verified_fix=False,numerical_workaround='Persistent original MATLAB session completed all 176 and independent numerical audits')
tracker['status']='NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN';tracker['full_G0_pass']=False
(base/'01_缺陷状态更新.json').write_text(json.dumps(tracker,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'00_从这里开始.md').write_text('''# G0软件与证据修复

**完整数值复验已通过；原生退出缺陷未关闭，G0整体仍未通过。**

[完整数值复验报告](reports/G0完整数值复验报告_退出门槛未关闭_20261107.md) · [数值子验收回执](runs/numerical_session_v10_20261107/evidence/NUMERICAL_SUBGATE_DONE.json) · [当前状态](G0_PARTIAL_STATUS.json)

176新轨迹、214控制器检查、104窗口完成；2992物理与2816控制数组精确一致，16544原非诊断字段一致，新诊断误报0。软件修复没有带来控制性能改善。电磁几何、真实ANSYS电机和热额定仍待完成。全部历史失败保留，无G0整体验收标记。
''',encoding='utf-8')
(base/'README_运行入口.md').write_text('''# 当前软件与数值证据入口

**数值子验收通过，G0整体未通过。** 最新报告为reports/G0完整数值复验报告_退出门槛未关闭_20261107.md；数值回执在runs/numerical_session_v10_20261107/evidence/NUMERICAL_SUBGATE_DONE.json。该回执明确full_G0_pass=false，不能替代G0_ACCEPTANCE_DONE.json。

本轮用原E:/matlab R2021b 9.11.0.1769968，一个常驻会话、JVM启用和专用英文偏好目录，完成全部176条新轨迹、214检查及104窗口，再由Python独立核对2992/2816数组、原字段和全部派生输出。未调整物理/控制参数、种子或校准。

生产代码在work；常驻数值入口tools/run_persistent_numerical.ps1。它是保留退出缺陷的数值替代流程：生产程序不自动关闭MATLAB，不能据此评定退出码稳定。该版本入口固定本轮路径并拒绝覆盖；下一轮需另建输出/偏好目录及冻结计划，先复核运行环境和历史依赖，不能覆盖旧数据。

独立检查脚本diagnostics_20261107/audit_persistent_numeric.py与verify_persistent_outputs.py，分析依赖版本见同目录requirements_frozen.txt。审计输出在persistent_numerical_audit；原始MAT/CSV与完整快照在本轮runs目录。轻量源码证据包不含大体积结果MAT、许可证或原始crash dump。

旧逐进程入口tools/run_repair_pipeline.ps1与accept_g0.ps1仍保留，schema7绑定源码、MATLAB/Python、entry/JVM、并发/分区和偏好策略。所有已知失败轮次和中断/恢复记录保留；在原生故障解决前，不能把这些入口或小样本当作稳定路线。数值门槛没有因常驻方案降低。

诊断按最终指令的名义预测计算，有限研究评价界为80kN·m；是否满足预测界、是否执行约束和真实支路转矩分别读取。向量/总量介入分开，完整治理未知向量基线须读取unknown字段。guard规则、节点、校准数据哈希不符拒绝旧契约。

G1有效降峰、电磁几何、真实ANSYS电机及热额定仍需独立完成；原综合性能门槛仍未通过。
''',encoding='utf-8')
index=base.parent/'00_全部数据从这里开始.md'
text=index.read_text(encoding='utf-8-sig');lines=text.splitlines()
updated=[]
for line in lines:
    if line.startswith('2026-11-06：新增[G0'):
        line='2026-11-07：[G0完整数值复验报告](G0_软件与证据修复_20261105_v1/reports/G0完整数值复验报告_退出门槛未关闭_20261107.md)已完成：176新轨迹、214检查、104窗口及2992/2816数组核对通过；原生退出缺陷未关闭，G0整体未通过。原始新数据单独保留在G0运行目录，原全量整理包保持历史版本。'
    updated.append(line)
index.write_text('\n'.join(updated)+'\n',encoding='utf-8')

target=base/(sys.argv[1] if len(sys.argv)>1 else 'G0_源码与176条数值验收证据_退出缺陷开放_20261107.zip')
if target.exists():raise RuntimeError('Refuse overwrite a completed delivery archive')
files=[]
def add_tree(folder,allowed=None):
    for p in folder.rglob('*'):
        if not p.is_file() or '.venv' in p.parts or '__pycache__' in p.parts:continue
        if p.name.endswith(('.raw.txt','.raw.log','.lock','.tmp','.partial')) or p.suffix in ['.dmp','.lic','.exe','.dll']:continue
        if p.name=='prior_access_violation_background_addons_stack.txt':continue
        if allowed is None or p.suffix in allowed:files.append(p)
for folder in ['work','reports','evidence','environment']:add_tree(base/folder)
for folder in ['tools','tests']:files.extend(p for p in (base/folder).iterdir() if p.is_file() and p.suffix in ['.py','.ps1','.m'])
files.extend(p for p in base.iterdir() if p.is_file() and p.suffix in ['.md','.json'])
files.extend(checks)
add_tree(base/'official_update',{'.json','.md','.ps1','.m','.csv','.log','.txt'})
add_tree(base/'diagnostics_20261107',{'.json','.csv','.py','.txt'})
for folder in ['matlab','config','vendor','dependency','runner_scripts','evidence','logs']:
    add_tree(run/folder)
add_tree(run/'results',{'.csv','.json','.txt'})
for folder in ['tests/isolated_preferences_probe_20261106/evidence','tests/guarded_interactive_exit_20261107/evidence']:
    add_tree(base/folder,{'.json'})
pointer=read(base/'official_update/current_runtime_validation.json');add_tree(Path(pointer['directory']),{'.json','.csv','.m','.log'})
files.append(run/'build_week4_summary.py')
entries=[dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(set(files))]
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for item in entries:archive.write(base/item['path'],item['path'])
    archive.writestr('PACKAGE_MANIFEST.json',json.dumps(entries,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    for item in entries:assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256']
package=dict(archive=target.name,sha256=sha(target),bytes=target.stat().st_size,files=len(entries),numerical_subgate_pass=True,full_G0_pass=False,
             large_result_MATs_included=False,raw_trajectory_directory=str(run/'results'),licenses_or_raw_dumps_included=False)
(base/'数值子验收交付包校验_20261107.json').write_text(json.dumps(package,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(package,ensure_ascii=True))
