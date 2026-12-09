from pathlib import Path
import json
from datetime import datetime, timezone

base = Path(__file__).resolve().parent.parent
read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
state = read(base / 'G0_PARTIAL_STATUS.json')
install = read(base / 'official_update/mpm_install_status.json')
binding = read(base / 'tools/test_runs/runtime_binding_20261106_v3/runtime_binding_checks.json')
assert binding['checks'] == binding['passed'] == 8
assert not (base / 'G0_ACCEPTANCE_DONE.json').exists()
state.update(
    checked_utc=datetime.now(timezone.utc).isoformat(),
    full_G0_pass=False,
    official_update_user_authorized=True,
    user_reported_admin_confirmation=True,
    official_updater_started=True,
    original_updater_failure='Failed to download release data',
    updater_blocker='Online updater release-data download failed; official MPM side-by-side route in progress',
    official_update_route='Official signed MATLAB Package Manager, R2021bU7, MATLAB and Optimization Toolbox',
    side_by_side_installation=install,
    runtime_binding_checks_passed=8,
    legacy_targeted_checks_passed=49,
    unit_or_fault_tests_passed=57,
    current_runner_schema='g0_run_manifest_v5',
    historical_failed_runs_resumable_with_current_launcher=False,
    performance_improvement_claimed=False,
    next_required_human_action=None,
)
phase = install['status']
if phase == 'INSTALLED_RUNTIME_VALIDATION_PENDING':
    state.update(status='G0_PARTIAL_NEW_RUNTIME_VALIDATION_PENDING', official_update_installed=True,
                 next_step='Verify actual MATLAB version and licenses; run targeted checks and a fresh complete regression')
elif phase == 'FAILED':
    state.update(status='G0_PARTIAL_OFFICIAL_INSTALL_FAILED', official_update_installed=False,
                 next_step='Inspect official MPM error and retain partial installation before selecting the next official remedy')
else:
    state.update(status='G0_PARTIAL_OFFICIAL_INSTALL_IN_PROGRESS', official_update_installed=False,
                 next_step='Wait for the owned official MPM process; do not start MATLAB from a partially installed directory')
(base / 'G0_PARTIAL_STATUS.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
text = f'''# G0官方更新与复验接续

**G0尚未整体验收通过。当前状态：{state['status']}。**

2026年11月6日，用户报告已通过管理员确认。重新启动签名有效的原装MathWorks更新器成功，界面和日志确认存在可用更新，但在线流程报`Failed to download release data`，未安装更新。历史Windows取消记录保留，不再把它描述为当前阻塞。

按既有官方修复授权，采用MathWorks官方MPM，在独立路径`E:/MATLAB_R2021b_U7_G0`安装指定的R2021b Update 7及Optimization Toolbox。MPM下载来自官方文档链接，文件数字签名Valid，SHA256见`official_update/mpm_download_receipt.json`。当前安装状态`{phase}`，具体以`official_update/mpm_install_status.json`与日志为准。原`E:/matlab`和完整备份继续保留。

更新后的运行器使用v5清单，绑定MATLAB入口、VersionInfo、8个关键运行库/求解器文件及Python入口哈希；每个MATLAB进程还会断言并回读实际根目录和版本。独立验收从计算清单选择同一运行环境，禁止静默回到原MATLAB；比较批次的两个worker均记录退出状态，超时只停止本入口拥有的进程。新增8项运行身份与拒绝检查通过，证据在`tools/test_runs/runtime_binding_20261106_v3`。它们与原49项检查分列，总计57项；完整176条、2992物理数组、2816控制数组及9974/840诊断纠正仍待独立完成。

v1—v4失败目录及修改前启动器已保留。本次新运行必须使用新目录，不覆盖旧结果。官方更新或新安装成功不等于原生异常已经解决，也不等于控制性能改善。电磁几何、热额定和真实ANSYS电机建模仍未完成。

后续顺序：确认官方安装完成 → 核对实际版本与Optimization许可 → 短任务及故障退出检查 → 在新目录完成176条与窗口审计 → 独立比较全部信号和派生表 → 满足原门槛后才写G0验收回执。数值有变化则如实报告，不能降低门槛或调参抹平差异。

官方来源：[MPM下载](https://www.mathworks.com/help/install/ug/get-mpm-os-command-line.html)、[MPM安装与指定更新版本](https://www.mathworks.com/help/install/ug/mpminstall.html)、[手工更新流程](https://uk.mathworks.com/matlabcentral/answers/1938874-how-do-i-manually-install-an-update-for-matlab-r2018b-through-r2022b)。
'''
(base / 'reports/G0官方更新与复验接续_20261106.md').write_text(text, encoding='utf-8')
(base / '00_从这里开始.md').write_text('# G0软件与证据修复\n\n**整体尚未通过验收。** 最新进度见[官方更新与复验接续](reports/G0官方更新与复验接续_20261106.md)、[当前状态](G0_PARTIAL_STATUS.json)。\n\n原四轮失败和阶段报告保留；当前执行官方MPM独立目录安装及后续验证。运行器已增加版本与可执行文件绑定，旧失败尝试不能用新版入口续跑。\n', encoding='utf-8')
print(json.dumps({'status': state['status'], 'official_installation_status': phase, 'targeted_checks': 57}))
