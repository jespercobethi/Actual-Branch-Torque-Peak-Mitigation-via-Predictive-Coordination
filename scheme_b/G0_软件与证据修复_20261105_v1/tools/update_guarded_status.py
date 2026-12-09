from pathlib import Path
from datetime import datetime,timezone
import json

base=Path(__file__).resolve().parent.parent
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
if (base/'G0_ACCEPTANCE_DONE.json').exists():raise SystemExit('Accepted receipt exists; preserve certified files for final reconciliation')
controller=read(base/'evidence/original_guarded_continuation_status.json')
run=Path(controller['run_root'])
manifest=read(run/'evidence/run_manifest.json')
progress=read(run/'evidence/pipeline_progress.json') if (run/'evidence/pipeline_progress.json').exists() else {}
done=len(list((run/'results').rglob('*_DONE.json')))
failed=len(list((run/'results').rglob('*_FAILED.json')))
audit=read(base/'diagnostics_20261107/readonly_audit_result.json')
exceptions=read(base/'tests/task_exception_propagation_20261107/task_exception_checks.json')
assert exceptions['passed']==2 and audit['nonexact_arrays']==0
state=read(base/'G0_PARTIAL_STATUS.json')
state.update(status='G0_PARTIAL_GUARDED_JVM_RUNNING' if controller['status']=='RUNNING' else 'G0_PARTIAL_GUARDED_JVM_FAILED',
             checked_utc=datetime.now(timezone.utc).isoformat(),full_G0_pass=False,
             current_matlab_root=manifest['runtime_identity']['matlab_root'],current_matlab_version=manifest['runtime_identity']['version'],
             current_entry_mode=manifest['entry_mode'],current_jvm_enabled=manifest['java_vm_enabled'],
             preference_isolation_mode=manifest['preference_isolation_mode'],preference_isolation_root=manifest['preference_isolation_root'],
             run_root=str(run),committed_trajectories=done,task_failures=failed,current_pipeline_phase=progress.get('phase'),current_controller=controller,
             unit_or_fault_tests_passed=65,runtime_binding_checks_passed=11,task_exception_propagation_checks_passed=2,resume_provenance_checks_passed=3,
             independent_frozen_audit_trajectories=176,independent_v7_pairs_compared=26,
             independent_v7_physical_arrays=442,independent_v7_controller_arrays=416,independent_v7_nonexact_arrays=0,
             full_176_fresh_array_regression='PENDING_CURRENT_RUN',vendor_native_root_cause_resolved=False,
             official_u7_previously_installed=True,official_u7_directory_present_now=(Path('E:/MATLAB_R2021b_U7_G0').exists()),
             official_u7_activation_required_for_this_run=False,next_required_human_action=None,
             next_step='Follow the owned guarded-r/JVM run and unchanged independent numerical gates; stop and preserve evidence on any failure')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
report=f'''# 2026-11-07 G0修复与原MATLAB复验

**当前仍使用E:/matlab R2021b；G0整体尚未通过。**

## 已确认的结果

- v7临时偏好目录串行运行在26/176条后出现0xC0000374。25个积分进程正常退出，另1个写完数据后原生崩溃；其数据与失败记录同时保留，不记作整批通过。
- 独立Python只读审计已读取全部176条冻结记录，复现64条验证guard中的9974/840个旧错误可行标记。该重算不是176条新代码回归。
- 已生成的26对新旧轨迹，442项物理数组、416项控制数组全部一致，新诊断差异0。此结果包含一个原生失败进程已完整提交的数据；不据此宣称该进程正常。
- 三份堆异常转储的故障线程均经Windows DbgHelp离线展开，DeclarativeServices1.dll模块的相对地址序列相同。最近PE导出名称并非私有PDB函数定位；最初写坏位置和所有异常是否同因仍未确定。转储只在本机读取。
- 发现并修复run_week4_batch捕获异常后只写FAILED但返回0的问题。同一坏配置对测，修复前0、修复后1，均无MAT/DONE；新增2项检查通过。

## 本轮明确声明的运行条件

启动方式`{manifest['entry_mode']}`、JVM启用`{manifest['java_vm_enabled']}`、一个并发进程、每个积分和比较进程一条轨迹，每次启动独立英文偏好目录。受控-r方式在基础工作区执行，所有MATLAB异常打印后quit(1,'force')，成功才quit(0,'force')；原生非零退出和超时始终判失败。force是文档规定的跳过finish选项，不是强杀后把状态改为成功。

早期-r探针漏记实际JVM状态，正式预检发现JVM启用却声明无JVM，已退出1并阻止整批。当前按实际JVM启用重新通过核心13项、LP/QP和故意错误验证。8条受控退出真实任务也通过，但不作为整批通过证据。

当前目录`{run}`；状态`{controller['status']}`，阶段`{controller['phase']}`，已提交{done}/176，任务FAILED回执{failed}。门槛仍为176条、214控制器检查、104窗口、2992/2816精确数组、诊断及全部派生数据检查。针对性类型为65项（49+11+2+3）；重复执行不累加。用户确认手动中断后，同一manifest按审核记录恢复，23份已提交数据重验、1份完整MAT恢复及152份新计算独立分类；原日志归档，数值门槛和生产器不变。

本轮未调任务、随机种子、控制或物理参数、校准值。此前失败轮次和额外Update7安装/许可记录保留；当前未发现额外Update7目录，本轮不依赖它。电磁几何、真实ANSYS电机、热额定及综合性能改善仍未完成。

进度看`evidence/original_guarded_continuation_status.json`、本轮pipeline_progress及逐进程日志；只有独立验收完成后才可能生成G0_ACCEPTANCE_DONE.json。
'''
(base/'reports/G0修复与原MATLAB受控退出复验_20261107.md').write_text(report,encoding='utf-8')
(base/'00_从这里开始.md').write_text('''# G0软件与证据修复

**当前使用原MATLAB受控-r启动、实际JVM启用、临时偏好目录和单任务串行方式复验；G0整体未通过。**

[2026-11-07最新进度](reports/G0修复与原MATLAB受控退出复验_20261107.md) · [当前状态](G0_PARTIAL_STATUS.json) · [运行说明](README_运行入口.md)

176条冻结诊断已只读重算，26对新旧数据的442/416数组一致。任务异常传播新增修复已对测；整批新回归及独立验收仍在执行。全部失败历史保留。
''',encoding='utf-8')
print(json.dumps(dict(status=state['status'],committed=done,phase=progress.get('phase'),full_G0_pass=False)))
