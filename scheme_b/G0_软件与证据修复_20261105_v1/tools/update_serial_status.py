from pathlib import Path
from datetime import datetime, timezone
import json

base = Path(__file__).resolve().parent.parent
read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
if (base / 'G0_ACCEPTANCE_DONE.json').exists():
    raise SystemExit('Acceptance receipt exists; preserve certified files and reconcile the final delivery separately')
controller = read(base / 'evidence/original_serial_continuation_status.json')
run = Path(controller['run_root'])
validation_pointer = read(base / 'official_update/current_runtime_validation.json')
validation = read(Path(validation_pointer['directory']) / 'runtime_validation.json')
assert validation['actual_root'].replace('\\', '/').lower() == 'e:/matlab'
assert validation['core_checks'] == validation['core_passed'] == 13
committed = len(list((run / 'results').rglob('*_DONE.json')))
task_failures = len(list((run / 'results').rglob('*_FAILED.json')))
progress = read(run / 'evidence/pipeline_progress.json') if (run / 'evidence/pipeline_progress.json').exists() else {}
state = read(base / 'G0_PARTIAL_STATUS.json')
state.update(
    status='G0_PARTIAL_ORIGINAL_RUNTIME_SERIAL_RUNNING' if controller['status'] == 'RUNNING' else 'G0_PARTIAL_ORIGINAL_RUNTIME_SERIAL_FAILED',
    checked_utc=datetime.now(timezone.utc).isoformat(),
    production_route='EXISTING_MATLAB_SINGLE_TASK_SERIAL', current_matlab_root='E:/matlab',
    current_matlab_version=validation['actual_version'], production_optimization_license=validation['optimization_license'],
    production_runtime_smoke_passed=True, production_core_checks_passed=13,
    official_u7_activation_required_for_this_run=False, next_required_human_action=None,
    updater_blocker=None, run_root=str(run), workers=1, max_tasks_per_process=1,
    committed_trajectories=committed, task_failures=task_failures,
    current_pipeline_phase=progress.get('phase'), current_controller=controller,
    full_G0_pass=False, performance_improvement_claimed=False,
    next_step='Continue the owned serial run; stop and retain evidence on any nonzero process exit; use the unchanged complete numerical gate',
)
(base / 'G0_PARTIAL_STATUS.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
report = f'''# 原MATLAB单任务串行复验进度

**可以使用原安装。本轮已切回E:/matlab；G0整体仍未通过验收。**

按用户2026年11月6日的最新选择，使用现有`{validation['actual_version']}`，不等待新装Update 7的激活。原版已实测正常启动，Optimization Toolbox许可检出为1，核心13项、LP/QP及故意失败退出验证通过。证据在`tools/test_runs/original_serial_runtime_20261106`；此前额外原版复查也保留。

当前运行目录：`{run}`。控制进程状态`{controller['status']}`，阶段`{controller['phase']}`；已提交轨迹{committed}/176，任务FAILED回执{task_failures}。文件提交数不等于整体验收；还必须检查每个进程最终退出及全部独立验收。

## 本轮运行协议

- 一个MATLAB计算进程同时运行，每个积分进程只完成一条轨迹；176个任务恰好各出现一次，分区计划已校验。
- 保持基础工作区settings初始化、无JVM数值模式、Windows.NET流式哈希及v5运行环境/源码/配置绑定。
- 独立信号比较也采用一个进程处理一条轨迹，串行进行。不是只拆分积分而继续并发整批比较。
- 任务、随机种子、物理模型、控制参数、校准值和数值验收标准未调整。仍需全部176条、214控制器检查、104窗口审计、2992物理数组与2816控制数组精确一致，以及9974/840诊断误报纠正、指标和派生文件检查。
- 原四轮失败、Update 7成功安装与许可失败均保留。单任务串行是新的运行条件，需要完整实跑验证，不能预先宣称原生崩溃已解决。

当前57类针对性检查不替代上述完整门槛；核心13项是在原安装下重新执行，重复执行不叠加成新检查数。电磁几何、真实ANSYS电机、热额定和综合降峰仍按原计划另行验收。

进度看`evidence/original_serial_continuation_status.json`、本运行的`evidence/pipeline_progress.json`及逐进程日志。G0只有在独立验收结束后才可能写`G0_ACCEPTANCE_DONE.json`。
'''
(base / 'reports/G0原MATLAB串行复验进度_20261106.md').write_text(report, encoding='utf-8')
(base / '00_从这里开始.md').write_text('''# G0软件与证据修复

**当前使用原MATLAB进行单任务、单进程串行复验；G0整体仍未通过。**

[原MATLAB复验进度](reports/G0原MATLAB串行复验进度_20261106.md) · [当前状态](G0_PARTIAL_STATUS.json) · [运行说明](README_运行入口.md)

原版许可、13项核心检查、LP/QP及故意失败退出已复查通过。新装Update 7和其许可失败记录保留；本轮不等待新版激活。冻结数据及原四轮失败仍保留。
''', encoding='utf-8')
print(json.dumps({'status': state['status'], 'committed': committed, 'task_failures': task_failures, 'phase': progress.get('phase'), 'full_G0_pass': False}))
