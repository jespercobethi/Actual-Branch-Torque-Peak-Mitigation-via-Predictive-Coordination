from pathlib import Path
from datetime import datetime, timezone
import json

base = Path(__file__).resolve().parent.parent
read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
if (base / 'G0_ACCEPTANCE_DONE.json').exists():
    raise SystemExit('Certified G0 receipt exists; do not replace accepted files with partial status')
controller = read(base / 'evidence/original_isolated_continuation_status.json')
run = Path(controller['run_root'])
pointer = read(base / 'official_update/current_runtime_validation.json')
validation = read(Path(pointer['directory']) / 'runtime_validation.json')
probe = read(base / 'tests/isolated_preferences_probe_20261106/evidence/preference_probe_result.json')
assert probe['all_process_exit_zero'] and probe['trajectories'] == 8 and probe['user_preferences_snapshot_unchanged']
assert validation['preference_isolation_mode'] == 'fresh_per_process' and validation['core_passed'] == 13
progress = read(run / 'evidence/pipeline_progress.json') if (run / 'evidence/pipeline_progress.json').exists() else {}
committed = len(list((run / 'results').rglob('*_DONE.json')))
task_failures = len(list((run / 'results').rglob('*_FAILED.json')))
state = read(base / 'G0_PARTIAL_STATUS.json')
state.update(status='G0_PARTIAL_ORIGINAL_ISOLATED_RUNNING' if controller['status'] == 'RUNNING' else 'G0_PARTIAL_ORIGINAL_ISOLATED_FAILED',
             checked_utc=datetime.now(timezone.utc).isoformat(), full_G0_pass=False,
             production_route='EXISTING_MATLAB_SERIAL_FRESH_PREFERENCES', current_matlab_root='E:/matlab',
             current_matlab_version=validation['actual_version'], production_core_checks_passed=13,
             production_optimization_license=validation['optimization_license'],
             unit_or_fault_tests_passed=58, runtime_binding_checks_passed=9,
             preference_isolation_probe_trajectories=8, preference_isolation_probe_exit_zero=8,
             preference_probe_user_snapshot_unchanged=True,
             preference_isolation_mode='fresh_per_process', preference_isolation_root=controller['preference_isolation_root'],
             official_u7_activation_required_for_this_run=False, next_required_human_action=None,
             run_root=str(run), workers=1, max_tasks_per_process=1, committed_trajectories=committed,
             task_failures=task_failures, current_pipeline_phase=progress.get('phase'), current_controller=controller,
             default_preferences_serial_attempt={'run':'full_regression_v6_original_serial','committed':5,'clean_simulation_exits':4,'native_failures':1,'status':'FAILED'},
             next_step='Continue the owned fresh-preference serial workflow, then apply all original numerical acceptance gates')
(base / 'G0_PARTIAL_STATUS.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
report = f'''# 原MATLAB偏好隔离串行复验进度

**当前使用原E:/matlab进行正式复验；G0整体尚未通过。**

用户选择继续使用现有MATLAB后，已确认`{validation['actual_version']}`可正常启动，Optimization许可为1，核心13项、LP/QP和故意失败退出检查通过。默认偏好目录下的单任务串行v6仍在第5条写完后发生0xC0000374；4个积分进程正常退出、5条数据提交，仍登记为FAILED。

按MathWorks官方按实例设置`MATLAB_PREFDIR`的方法，另建英文临时目录完成8条基线探针，包括刚才失败的任务。8个进程全部退出0，实际prefdir均核对为所分配目录，所测原用户偏好目录前后哈希一致。探针只是限定检查，不能代替完整回归。此隔离配置下也重新通过核心13项及LP/QP、故意失败验证。

## 当前正式运行

- 目录：`{run}`。
- 控制进程：`{controller['status']}`，阶段`{controller['phase']}`；已提交轨迹{committed}/176，任务FAILED回执{task_failures}。提交数不代表进程全部正常或G0通过。
- 每次只运行一个MATLAB计算进程，每个积分/比较进程一条轨迹；每次启动创建新的英文偏好目录，通过子进程环境传入，不设置Windows用户/系统环境变量。主入口和独立比较均检查并回读实际prefdir。
- v6运行清单绑定源码、配置、MATLAB/Python、并发/分区及偏好隔离策略；策略不一致拒绝续跑。新增运行身份/策略检查9项通过，与原49项分列，总计58类；重复执行核心13项不叠加为新检查。
- 任务、种子、控制/模型参数、校准和数值验收标准保持冻结。原176条、214控制器检查、104窗口、2992物理数组、2816控制数组以及9974/840诊断纠正门槛全部保留。
- 原四轮失败、默认偏好串行v6失败、Update 7安装及许可失败、8条隔离探针均保留；本轮176条不复用它们的轨迹。

当前不能宣称原生故障已解决、综合性能提高、电磁几何/真实ANSYS电机/热额定完成。只有全部独立验收通过后才可能创建`G0_ACCEPTANCE_DONE.json`。

进度：`evidence/original_isolated_continuation_status.json`、本轮`evidence/pipeline_progress.json`及逐进程日志。当前owner PID为{controller['owner_pid']}，不要重复启动。

官方依据：[按MATLAB实例设置独立偏好目录](https://www.mathworks.com/matlabcentral/answers/93696-how-do-i-change-the-matlab-preferences-directory-location)。
'''
(base / 'reports/G0原MATLAB偏好隔离串行复验进度_20261106.md').write_text(report, encoding='utf-8')
(base / '00_从这里开始.md').write_text('''# G0软件与证据修复

**当前使用原MATLAB，以单任务串行和每进程临时偏好目录进行正式复验；G0整体未通过。**

[最新复验进度](reports/G0原MATLAB偏好隔离串行复验进度_20261106.md) · [当前状态](G0_PARTIAL_STATUS.json) · [运行说明](README_运行入口.md)

原版许可及核心13项、LP/QP和故意失败检查通过，8条偏好隔离探针正常退出。原四轮失败及默认偏好串行v6失败保留，新装Update 7的许可失败不阻塞本轮原版计算。完整176条与全部独立数值门槛仍待验收。
''', encoding='utf-8')
print(json.dumps({'status':state['status'],'committed':committed,'phase':progress.get('phase'),'full_G0_pass':False}))
