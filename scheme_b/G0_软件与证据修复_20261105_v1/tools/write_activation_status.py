from pathlib import Path
from datetime import datetime, timezone, timedelta
import json, hashlib, zipfile

base = Path(__file__).resolve().parent.parent
read = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
install = read(base / 'official_update/mpm_install_status.json')
integrity = read(base / 'official_update/post_install_integrity.json')
assert install['status'] == 'INSTALLED_RUNTIME_VALIDATION_PENDING' and install['exit_code'] == 0
assert install['installed_description'] == 'Update 7'
assert integrity['original_critical_unchanged'] and integrity['repair_source_mismatches'] == 0
assert not (base / 'G0_ACCEPTANCE_DONE.json').exists()
assert not (base / 'official_update/current_runtime_validation.json').exists()
assert 'License Manager Error -8' in (base / 'official_update/u7_ascii_license_probe.log').read_text(encoding='utf-8-sig')
state = read(base / 'G0_PARTIAL_STATUS.json')
state.pop('matlab_installation_modified', None)
state.update(
    status='G0_PARTIAL_LICENSE_ACTIVATION_REQUIRED', checked_utc=datetime.now(timezone.utc).isoformat(),
    full_G0_pass=False, official_update_installed=True, additional_official_installation_created=True,
    official_installation=install, original_installation_critical_bytes_unchanged=True,
    official_installer_updated_path_and_file_associations=True,
    repair_source_files=157, repair_source_mismatches=0,
    updater_blocker='Official Update 7 installation completed; license checkout is now the blocker',
    new_runtime_startup_without_license='LICENSE_MANAGER_ERROR_-1',
    new_runtime_existing_license='LICENSE_MANAGER_ERROR_-8_523',
    new_runtime_ascii_license_copy='SAME_-8_523_WITH_IDENTICAL_FILE_BYTES',
    new_runtime_core_checks='NOT_EXECUTED_LICENSE_CHECKOUT_FAILED',
    new_runtime_controller_checks='NOT_EXECUTED', new_runtime_full_regression_started=False,
    original_49_check_scope='Historical base R2021b runtime',
    additional_8_check_scope='Runtime file identity and fail-closed rejection; no licensed simulation',
    next_required_human_action='Complete official activation for the new R2021b Update 7 installation with valid MATLAB and Optimization Toolbox authorization',
    next_step='After activation, verify actual license checkout; use a fresh runtime-validation output directory before full regression',
)
(base / 'G0_PARTIAL_STATUS.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
update = read(base / 'official_update/update_status.json')
update.update(status='OFFICIAL_U7_INSTALLED_LICENSE_ACTIVATION_REQUIRED', official_update_installed=True,
              installed_version=install['installed_version'], installed_root=install['destination'],
              license_error='-8,523', next_step=state['next_step'])
(base / 'official_update/update_status.json').write_text(json.dumps(update, ensure_ascii=False, indent=2), encoding='utf-8')

def local_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone(timedelta(hours=9))).strftime('%Y-%m-%d %H:%M:%S JST')

report = f'''# G0官方更新与许可阻塞报告

**官方Update 7已经安装成功，G0整体仍未通过验收。当前需要完成新版MATLAB的有效授权。**

本报告记录2026年11月6日的当前阶段，不能用作G0_PASS证书。`G0_ACCEPTANCE_DONE.json`不存在。

## 已完成的官方修复动作

- 原装在线更新器已成功启动，检测到可用更新，但因`Failed to download release data`退出，日志保留。
- 改用MathWorks官方MPM，下载程序数字签名Valid，指定`R2021bU7`，在`{install['destination']}`安装MATLAB与Optimization Toolbox。
- 安装开始：{local_time(install['started_utc'])}；完成：{local_time(install['finished_utc'])}。MPM退出码0，厂商日志为`End - Successful`，VersionInfo确认为`{install['installed_version']}`、`R2021b`、`Update 7`。安装程序按官方流程更新了PATH和文件关联。
- 原`E:/matlab`的9个关键文件仍与更新前及完整备份一致。修复源码/配置157份文件与更新前清单一致。完整备份仍位于`E:/MATLAB_R2021b_before_G0_update_20261106`，约28.13GiB。

## 当前阻塞及边界

首次新版启动返回License Manager Error -1（未找到许可证）；通过官方`-c`参数指向原安装已有许可证后，授权管理器返回`-8,523`。使用哈希完全相同的英文路径副本再次检查，仍为`-8,523`。没有改写许可证内容。仅凭此错误不能确认具体授权不匹配原因；下一步使用官方激活工具完成有效授权。

新版尚未进入13项核心数值检查、LP/QP验证、214项控制器检查或完整176条仿真。因此当前不能评价Update 7是否解决了原生崩溃，也不能评价性能改善。首次启动失败目录`official_update/u7_runtime_validation`和接续程序的11份源码快照、计划、日志均保留在`official_update/continuation_attempt1_licensing_failed`。

## 软件与证据修复进展

- B01/B03/B04：最终指令诊断、配置/校准绑定和向量/总量介入记录修复仍在work源码中，原49项针对性检查通过，尚待完整回归验收。
- B02/B19：统一入口、依赖预检、任务提交与恢复检查已实施。此次又补充v5运行清单，绑定MATLAB/Python入口、版本、8个关键运行库/求解器文件哈希，每个MATLAB进程核验实际根目录及版本；新增8项运行身份与拒绝检查通过。
- 总计57种针对性检查中，原49项属于旧R2021b环境；新增8项属于文件身份与拒绝检查。原214项控制器检查也属于旧环境，不能自动移记为Update 7通过。
- 四轮旧环境完整尝试仍保留为FAILED：v1为170/176，v2为112/176，v3为36/176，v4为56/176。没有拼接为一次完整运行。
- 2992项物理数组、2816项控制数组、9974/840误报的完整纠正证明仍未完成。

## 人工激活后的接续

1. 在`E:/MATLAB_R2021b_U7_G0/bin/win64/activate_matlab.exe`中，以有MATLAB与Optimization Toolbox授权的账户或有效许可证完成官方激活。当前窗口标题为“登录或提供许可证文件”。
2. 先核对新版实际许可、版本和求解器来源，重做13项核心检查、LP/QP和故意失败退出。新的检查目录使用`u7_runtime_validation_v2`，保留首次失败目录。
3. 成功后才在`runs/full_regression_v5_u7`进行全新176条、214项控制器检查及104窗口审计；之后独立核对全部信号与汇总。运行环境变化或结果不一致须如实记录，不调整物理参数或放宽门槛去消除差异。

接续入口：`official_update/continue_u7_g0.ps1 -ValidationOutputName u7_runtime_validation_v2`。该入口也会先做许可/短验证；任一步失败则停止。只有所有独立验收通过后才创建G0通过回执。

电磁几何、真实ANSYS电机、热额定及G1性能改善继续保持未完成。

官方依据：[MPM安装及指定更新版](https://www.mathworks.com/help/install/ug/mpminstall.html)、[Windows启动与-c参数](https://www.mathworks.com/help/matlab/ref/matlabwindows.html)、[R2022a及更早版本激活工具](https://www.mathworks.com/matlabcentral/answers/99457-how-do-i-activate-matlab-or-other-mathworks-products)。
'''
(base / 'reports/G0官方更新与许可阻塞报告_20261106.md').write_text(report, encoding='utf-8')
guide = base / 'official_update/官方更新接续说明.md'
old_guide = base / 'official_update/官方更新接续说明_更新前历史.md'
if not old_guide.exists():
    old_guide.write_bytes(guide.read_bytes())
guide.write_text('''# 当前接续：官方Update 7已装好，待有效授权

新版位于`E:/MATLAB_R2021b_U7_G0`，实际VersionInfo为9.11.0.2358333、R2021b Update 7。官方MPM退出0并记录End - Successful。原安装与备份保留。

当前阻塞为新版许可：默认启动-1，读取原许可证及英文路径相同副本均-8,523。新版尚未开始数值检查；G0没有通过。

请在新版`bin/win64/activate_matlab.exe`的“登录或提供许可证文件”窗口完成官方激活。需要MATLAB和Optimization Toolbox有效授权；如账户没有相应授权，请由许可证管理员提供。身份验证在本机官方窗口完成。

完成后先检查许可/版本/求解器并重做短验证，再启动完整回归。首次失败目录不要覆盖；接续命令为`official_update/continue_u7_g0.ps1 -ValidationOutputName u7_runtime_validation_v2`。完整报告见`../reports/G0官方更新与许可阻塞报告_20261106.md`。
''', encoding='utf-8')
(base / '00_从这里开始.md').write_text('''# G0软件与证据修复

**官方R2021b Update 7已安装；G0整体仍未通过，当前需完成有效授权。**

[最新阶段报告](reports/G0官方更新与许可阻塞报告_20261106.md) · [当前状态](G0_PARTIAL_STATUS.json) · [激活后接续](official_update/官方更新接续说明.md)

原49项针对检查及214控制器检查属于旧环境；新增8项运行身份检查通过。新版因许可证错误尚未进入数值检查与完整176条回归。四轮旧失败、首次新版许可失败和全部原始数据保留。
''', encoding='utf-8')
entry = base / 'README_运行入口.md'
text = entry.read_text(encoding='utf-8-sig')
old = '**2026-11-06最新：G0整体未通过。** v1—v4均原生异常失败，官方MPM正在独立目录准备R2021b Update 7环境。以`G0_PARTIAL_STATUS.json`及`reports/G0官方更新与复验接续_20261106.md`为当前状态。当前启动器为v5，旧失败目录保留，不能用新版入口续跑。'
new = '**2026-11-06最新：官方R2021b Update 7已安装，G0整体未通过。** 当前新版许可错误-8,523，数值检查尚未执行。以`G0_PARTIAL_STATUS.json`及`reports/G0官方更新与许可阻塞报告_20261106.md`为当前状态。运行器为v5；旧失败目录及首次新版启动失败均保留，不能覆盖续跑。'
assert old in text
entry.write_text(text.replace(old, new), encoding='utf-8')
handoff = base / 'evidence/CONTINUE_G0.md'
text = handoff.read_text(encoding='utf-8-sig')
text = text.replace('# G0执行接续状态\n', '''# G0执行接续状态

## 当前最高优先：官方安装成功，待激活

MPM已于2026-11-06 20:17 JST成功完成，退出0。新目录E:/MATLAB_R2021b_U7_G0，版本9.11.0.2358333、Update 7，MATLAB+Optimization Toolbox。原9关键文件与备份一致，work157份文件未变。

首次新版smoke在许可检出前失败：默认-1；-c原许可证及ASCII完全相同副本均-8,523。不是原生堆崩溃，核心13/控制器214/176条均未开始；不能判断Update7是否解决崩溃。G0依旧未通过。

第一次激活启动超时，用户报告无窗口；重新RunAs成功，进程27656，已观察并置前标题“登录或提供许可证文件”。用户需要手动完成账户/有效许可证验证；不能代操作身份窗口。当前有异步激活状态问题待用户回复。

首次controller及11个源码文件快照已存official_update/continuation_attempt1_licensing_failed。原u7_runtime_validation失败目录保留。激活后使用continue_u7_g0.ps1 -ValidationOutputName u7_runtime_validation_v2；原计划runs/full_regression_v5_u7未创建。成功短验证会写current_runtime_validation.json指针，build/report/package据此读取成功的新检查目录。

最新报告为reports/G0官方更新与许可阻塞报告_20261106.md，状态为G0_PARTIAL_STATUS.json。不要再次下载或重装已成功的Update7，不要重复使用旧的“等待安装”阶段说明。以下为历史阶段记录。
''', 1)
handoff.write_text(text, encoding='utf-8')

target = base / 'G0_核心修复与官方更新证据_待激活未整体验收_20261106_v2.zip'
if target.exists():
    raise RuntimeError('Refuse overwrite a stage delivery archive')
files = []
for folder in ['work', 'reports', 'evidence', 'environment']:
    files.extend(p for p in (base / folder).rglob('*') if p.is_file() and p.suffix not in ['.tmp', '.lock']
                 and p.name != 'prior_access_violation_background_addons_stack.txt')
for folder in ['tools', 'tests']:
    files.extend(p for p in (base / folder).iterdir() if p.is_file() and p.suffix in ['.py', '.ps1', '.m'])
files.extend(p for p in base.iterdir() if p.is_file() and p.suffix in ['.md', '.json'])
files.extend(p for p in (base / 'official_update').rglob('*') if p.is_file() and
             (p.suffix in ['.json', '.md', '.ps1', '.m', '.csv'] or p.name.endswith('.sanitized.log')
              or p.name in ['u7_existing_license_probe.log', 'u7_ascii_license_probe.log', 'smoke.log', 'mpm_installed_products.txt']))
files.extend([base/'tools/test_runs/runtime_binding_20261106_v3/runtime_binding_checks.json',
              base/'tools/test_runs/transactions/transaction_checks.json', base/'tools/test_runs_v4/preflight_checks.json'])
manifest = [dict(path=p.relative_to(base).as_posix(), bytes=p.stat().st_size, sha256=sha(p)) for p in sorted(set(files))]
with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for item in manifest:
        archive.write(base / item['path'], item['path'])
    archive.writestr('PACKAGE_MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    for item in manifest:
        assert hashlib.sha256(archive.read(item['path'])).hexdigest() == item['sha256']
receipt = dict(archive=target.name, sha256=sha(target), bytes=target.stat().st_size, files=len(manifest),
               full_G0_pass=False, raw_trajectory_MAT_included=False, license_files_included=False,
               official_MPM_executable_included=False, state='OFFICIAL_U7_INSTALLED_LICENSE_ACTIVATION_REQUIRED')
(base / '阶段交付包校验_v2.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False))
