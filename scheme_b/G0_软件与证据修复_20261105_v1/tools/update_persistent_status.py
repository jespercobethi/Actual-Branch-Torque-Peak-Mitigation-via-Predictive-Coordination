from pathlib import Path
from datetime import datetime,timezone
import json

base=Path(__file__).resolve().parent.parent
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
controller=read(base/'evidence/persistent_numerical_status.json')
run=Path(controller['run_root'])
progress=read(run/'evidence/session_progress.json') if (run/'evidence/session_progress.json').exists() else {}
trajectory_stages=['observed_baselines','ablations','development','calibration','context_development','validation']
done=sum(len(list((run/'results'/s).glob('*_DONE.json'))) for s in trajectory_stages)
windows=sum(len(list((run/'results'/(s+'_windows')).glob('*_DONE.json'))) for s in ['calibration','validation'])
failed=len(list((run/'results').rglob('*_FAILED.json')))
numerical=read(run/'evidence/NUMERICAL_SUBGATE_DONE.json') if (run/'evidence/NUMERICAL_SUBGATE_DONE.json').exists() else None
state=read(base/'G0_PARTIAL_STATUS.json')
state.update(status='NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN' if numerical else ('G0_PARTIAL_PERSISTENT_NUMERICAL_RUNNING' if controller['status']=='RUNNING' else controller['status']),
             checked_utc=datetime.now(timezone.utc).isoformat(),full_G0_pass=False,
             production_route='ONE_PERSISTENT_ORIGINAL_MATLAB_NUMERICAL_SESSION',current_matlab_root='E:/matlab',current_matlab_version='9.11.0.1769968',
             current_entry_mode='persistent_guarded_r',current_jvm_enabled=True,
             process_exit_stability_assessed=False,native_process_exit_gate_closed=False,vendor_native_root_cause_resolved=False,
             run_root=str(run),committed_trajectories=done,committed_window_audits=windows,task_failures=failed,
             current_session_progress=progress,current_controller=controller,numerical_subgate=numerical,
             unit_or_fault_tests_passed=65,runtime_binding_checks_passed=11,task_exception_propagation_checks_passed=2,resume_provenance_checks_passed=3,
             extra_u7_directory_present_now=Path('E:/MATLAB_R2021b_U7_G0').exists(),official_u7_activation_required_for_this_run=False,
             next_required_human_action=None,next_step='Complete the persistent numerical producer and independent exact array/metric audits. Keep vendor exit reliability open; do not generate overall G0 acceptance.')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
report=f'''# 2026-11-07 G0常驻会话数值验证

**继续使用原E:/matlab R2021b；G0整体未通过。当前只闭合数值证据，原生退出门槛保持开放。**

## 为什么采用常驻会话

短进程路线发生过原生堆异常0xC0000374。v7在26条后失败；三份堆异常离线转储的DeclarativeServices1.dll相对地址序列一致，但初始写坏位置仍未知。独立Python核对26对数据的442/416物理与控制数组完全一致，并在176条冻结记录复现9974/840错误可行标记；这不是176条完整新代码回归。

后续受控-r/JVM短进程v9先因用户确认的手动关闭而中断，在审查23份提交及1份完整MAT后授权恢复；恢复过程中只读校验旧数据后的退出又发生0xC0000005。新的原生异常文本在OrderedWorkQ的libxml2/HTTP/Add-On注册路径，原始记录和脱敏摘录保留。该失败不能再归为人工中断，也不能靠8条小样本通过关闭环境缺陷。

## 本轮声明与进度

新目录`{run}`，一个常驻原MATLAB会话，JVM启用、私有英文偏好目录，不自动退出。176条从头产生，未借用旧轮或探针数据；任务、种子、模型/控制参数和校准均冻结。当前已提交{done}/176条轨迹、{windows}/104窗口，任务FAILED记录{failed}；状态`{controller['status']}`，进度`{progress}`。

MATLAB先完成6阶段、214项控制器检查、104窗口、事件与轨迹审计，父程序生成Python汇总，再验证全部输出。之后独立Python逐数组核对176对新旧数据（2992物理、2816控制）、诊断、原非诊断指标及派生文件。成功也只写`NUMERICAL_SUBGATE_DONE.json`，明确`full_G0_pass=false`，不会生成G0_ACCEPTANCE_DONE。

当前独立数值子门槛：{numerical['status'] if numerical else '尚未完成'}。即使数值子门槛完成，退出稳定性仍未评估、原生缺陷未关闭。MATLAB先保留打开，不通过强杀、改退出码或忽略原生异常宣布G0整体成功。

## 本轮代码和针对性证据

- 最终指令诊断、配置/校准绑定、向量/总量介入和事务提交修复仍保留。
- 新增任务异常传播修复：同样的坏cfg，旧版返回0、新版返回1，均写FAILED且无MAT/DONE。
- 原生产器不变的合法中断恢复，新增来源审计：新积分、已提交哈希复核、完整MAT恢复分别登记；旧日志保留。数值门槛不变。
- 65类针对性检查=原49+11运行身份/启动/JVM拒绝+2异常传播+3恢复来源。核心13、LP/QP、真实启动状态和故意错误退出另按所用环境复核；重复执行不累加。

电磁几何、真实ANSYS电机建模、热额定和综合性能改善均未因这些软件工作而完成。

实时入口：`evidence/persistent_numerical_status.json`、本轮`evidence/session_progress.json`、`logs/persistent_session.log`；独立审计状态`evidence/persistent_audit_status.json`。原G0通过标记始终另行判定。
'''
(base/'reports/G0常驻会话数值验证与退出缺陷边界_20261107.md').write_text(report,encoding='utf-8')
(base/'00_从这里开始.md').write_text('''# G0软件与证据修复

**当前使用原MATLAB常驻会话生成完整数值证据；G0整体未通过，原生退出缺陷仍开放。**

[最新进度与边界](reports/G0常驻会话数值验证与退出缺陷边界_20261107.md) · [当前状态](G0_PARTIAL_STATUS.json) · [常驻生产状态](evidence/persistent_numerical_status.json) · [独立审计状态](evidence/persistent_audit_status.json)

数值子门槛与进程退出稳定性分开记录。即使完整数值验证通过，也不会自动生成G0整体验收标记。所有历史失败、中断、恢复和探针证据保留。
''',encoding='utf-8')
print(json.dumps(dict(status=state['status'],trajectories=done,windows=windows,phase=progress.get('phase'),full_G0_pass=False)))
