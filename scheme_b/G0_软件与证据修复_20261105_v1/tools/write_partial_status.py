from pathlib import Path
import json,hashlib,zipfile
base=Path(__file__).resolve().parent.parent
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
state=dict(status='G0_PARTIAL_ENVIRONMENT_BLOCKED',date='2026-11-06',full_G0_pass=False,
 code_repairs_implemented=['B01','B02','B03','B04','B19'],
 unit_or_fault_tests_passed=49,legacy_controller_checks_passed=214,
 full_176_physical_array_regression='NOT_COMPLETED',diagnostic_9974_840_full_repair_verification='PENDING_COMPLETE_REGRESSION',
 B05='G0_ASCII_PATH_AND_ARCHIVE_REOPEN_VERIFIED_S4_MOTOR_PENDING',B06='SETTINGS_INITIALIZATION_WORKAROUND_VERIFIED_NATIVE_STABILITY_UNRESOLVED',B20='OPEN_NATIVE_PROCESS_FAILURES',
 attempts=[dict(run='full_regression_v1',committed=170,native_failures=2),dict(run='full_regression_v2',committed=112,native_failures=1),dict(run='full_regression_v3',committed=36,native_failures=1),dict(run='full_regression_v4',committed=56,native_failures=2)],
 official_update_user_authorized=True,official_update_installed=False,
 updater_blocker='Windows elevation launch returned operation cancelled; updater did not start',
 source_installation='E:/matlab',backup='E:/MATLAB_R2021b_before_G0_update_20261106',
 backup_files=849998,backup_bytes=30208268826,backup_copy_failures=0,critical_backup_hashes_equal=True,
 frozen_project_results_preserved=True,matlab_installation_modified=False,
 next_required_human_action='Launch signed E:/matlab/bin/win64/update_installer.exe as administrator and complete any Windows identity/MathWorks login interaction; no automated authentication',
 performance_improvement_claimed=False,electromagnetic_model_complete=False,thermal_rating_complete=False)
assert not (base/'G0_ACCEPTANCE_DONE.json').exists()
tests=[('核心单元',base/'evidence/core_unit_checks.json'),('事务故障注入',base/'tools/test_runs/transactions/transaction_checks.json'),('路径/版本预检',base/'tools/test_runs_v4/preflight_checks.json'),('两目录实际启动',base/'evidence/portability_smoke_checks.json'),('汇总完整性',base/'evidence/summary_integrity_checks.json'),('任务分区',base/'evidence/bounded_runtime_checks.json'),('直接命令与错误传递',base/'evidence/direct_entry_checks.json'),('流式哈希',base/'evidence/streaming_hash_checks.json'),('无JVM实际任务及错误传递',base/'evidence/nojvm_runtime_checks.json')]
count=0;table=[]
for name,p in tests:
 q=load(p);assert q['checks']==q['passed'];count+=q['checks'];table.append(f'| {name} | {q["passed"]}/{q["checks"]} |')
assert count==49
for attempt in state['attempts']:
 root=base/'runs'/attempt['run'];actual=len(list((root/'results').rglob('*_DONE.json')))
 assert actual==attempt['committed'],(attempt,actual)
receipt=load(base/'official_update/backup_verification.json');assert receipt['all_critical_equal'] and receipt['copy_failed_files']==0
report='''# G0阶段修复与环境阻塞报告

## 当前结论

**G0整体尚未通过验收。** 软件修复已经实施，49项针对性检查和214项原控制器检查通过；但4轮整批尝试均发生MATLAB原生进程异常，完整176条新回归及2992物理/2816控制数组的最终证明未完成。不能用已提交文件、短测试通过或“代码看上去正确”代替整体验收。

本文件是阶段报告，不是G0_PASS证书。根目录没有`G0_ACCEPTANCE_DONE.json`。

## 已实施的修复

- B01：最终U后重算裸界、经验收紧界及是否执行约束，保留原分配器语义。旧9974/840误报是待整批验证的目标，不能宣称全部更正已验收。
- B02：参数化根目录、历史依赖预检、配置与运行manifest、完整汇总入口。中英文目录启动及缺依赖提前拒绝均有证据。
- B03：上下文与准入共用guard配置，规则/节点/校准哈希不一致则拒绝旧校准。0.08°/0.10°反例通过。
- B04：向量/总量介入分开；纯差模反例通过。未知向量基线明确标记，计数不能脱离unknown字段解释。
- B19：MAT/CSV校验和DONE最后提交，半成品恢复、损坏/缺失、重复恢复与版本不匹配故障注入通过；派生汇总另检查内容和任务数。
- B05的G0部分：3轮ANSYS空设计创建/保存/重开及中文归档→英文恢复均通过。实际电机模型、场求解和许可验证未完成。
- B06：settings基础工作区初始化能消除所测Settings退出错误；原生堆/访问异常仍未解决，不能关闭整体环境可靠性。

## 检查结果

| 检查组 | 结果 |
|---|---|
'''+ '\n'.join(table)+'''

这些49项均是有明确范围的功能/故障注入检查。部分短启动/8任务/16任务测试正常退出，但后续整批仍崩溃，全部不利结果保留；不以短测试推断长运行可靠。

## 四轮完整尝试

| 运行 | 已提交轨迹 | 原生异常进程 | 判定 |
|---|---:|---:|---|
| v1 | 170/176 | 2 | FAILED |
| v2，分批≤8 | 112/176 | 1 | FAILED |
| v3，直接命令 | 36/176 | 1 | FAILED |
| v4，无JVM+流式.NET哈希 | 56/176 | 2 | FAILED |

未静默覆盖失败记录，也未把不同尝试拼成一次“完整新运行”。原项目冻结数据与参数保留。当前没有正在运行的MATLAB计算任务。

原生码包括0xC0000374和0xC0000005。一份访问冲突文本栈位于OrderedWorkQ后台线程的Add-On注册/HTTP/XML路径；其他堆异常只有Windows事件，不能断言均为同一根因。分批、直接命令及无JVM均未单独或组合证明可靠。后三者只作为排查分支，不标为已解决。

## 官方更新与回退准备

用户已授权使用官方更新/修复方案。本机仅发现E:/matlab下的R2021b基础安装。MathWorks官方累积更新说明列至Update 7，但尚未取得并安装更新包；不保证该更新必然修复本机故障。

- 原安装已备份到`E:/MATLAB_R2021b_before_G0_update_20261106`。
- Robocopy复制849998个文件、30208268826字节（约28.13GiB），失败0；关键运行库、VersionInfo和优化入口的SHA256与备份一致。
- 现有`update_installer.exe`数字签名为Valid、签名者The MathWorks Inc.。
- 非提升启动返回“请求的操作需要提升”；按授权发起RunAs后，Windows返回“操作已被用户取消”。因此官方更新器未启动，安装目录尚未修改。
- 下一步需要用户手动以管理员运行`E:/matlab/bin/win64/update_installer.exe`，完成Windows确认及必要的MathWorks账号登录。自动化不代操作系统身份验证，不索取管理员密码。
- 更新后记录实际版本、工具箱/依赖与运行库哈希，重新做小回归，再启动全套176条与独立验收；发现数值变化如实记录，不重调物理参数去凑旧结果。

官方来源：[R2021b累积更新说明](https://www.mathworks.com/content/dam/mathworks/mathworks-dot-com/support/updates/r2021b/r2021b-updates-release-notes.pdf)、[R2018b—R2022b官方更新流程](https://uk.mathworks.com/matlabcentral/answers/1938874-how-do-i-manually-install-an-update-for-matlab-r2018b-through-r2022b)。离线包访问可能需要许可证管理员；未绕过下载认证。

## 文件与后续

- 修复源码：`work/`；入口：`tools/run_repair_pipeline.ps1`；只读进度与失败：`runs/*/evidence/`。
- 完整失败数据：`runs/full_regression_v1/v2/v3/v4`；环境试验：`environment/`；官方更新与备份回执：`official_update/`。
- 当前状态：`G0_PARTIAL_STATUS.json`。待运行环境稳定后，最终以独立验收和原子写入的`G0_ACCEPTANCE_DONE.json`为准。

G1降峰、ANSYS真实电机、电磁几何与热额定继续保持未完成。本轮不把软件修复、接口空工程或失败轨迹的负能量解释成性能收益。
'''
(base/'reports/G0阶段修复与环境阻塞报告.md').write_text(report,encoding='utf-8')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'00_从这里开始.md').write_text('# G0修复实施中 环境阻塞\n\n**整体未验收通过。** [阶段报告](reports/G0阶段修复与环境阻塞报告.md) · [当前状态](G0_PARTIAL_STATUS.json) · [运行说明](README_运行入口.md)\n\n49项针对检查通过，4轮整批原生异常均保留。官方更新安装备份完成，但Windows管理员请求返回取消；需要人工完成系统身份确认。\n',encoding='utf-8')
tracker=load(base.parent/'B方案修复与验收计划_20261105_v1/01_缺陷任务台账.json')
for issue in tracker['issues']:
 if issue['id'] in ['B01','B02','B03','B04','B19']:
  issue['status']='IMPLEMENTED_TARGETED_CHECKS_PASS_FULL_G0_PENDING';issue['verified_fix']=False
 elif issue['id']=='B05':issue['status']='G0_PATH_PASS_S4_MOTOR_PENDING';issue['verified_fix']=True
 elif issue['id']=='B06':issue['status']='SETTINGS_WORKAROUND_PASS_NATIVE_RUNTIME_OPEN';issue['verified_fix']=False
tracker['issues'].append(dict(id='B20',title='MATLAB原生进程稳定性',status='OPEN_OFFICIAL_UPDATE_ADMIN_BLOCKED',verified_fix=False))
tracker['count']=20;tracker['status']='G0_PARTIAL_ENVIRONMENT_BLOCKED'
(base/'01_缺陷状态更新.json').write_text(json.dumps(tracker,ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for folder in ['work','reports','evidence','environment']:
 for p in (base/folder).rglob('*'):
  if not p.is_file() or p.suffix in ['.tmp','.lock'] or p.name=='prior_access_violation_background_addons_stack.txt':continue
  files.append(p)
for folder in ['tools','tests']:
 files += [p for p in (base/folder).iterdir() if p.is_file() and p.suffix in ['.py','.ps1','.m']]
files += [p for p in base.iterdir() if p.is_file() and p.suffix in ['.md','.json']]
files += [p for p in (base/'official_update').glob('*.json')]
target=base/'G0_核心修复与阶段证据_未整体验收_20261106.zip'
if not target.exists():
 with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  manifest=[]
  for p in sorted(set(files)):
   rel=p.relative_to(base).as_posix();z.write(p,rel);manifest.append(dict(path=rel,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
  z.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
 with zipfile.ZipFile(target) as z:assert z.testzip() is None
 (base/'阶段交付包校验.json').write_text(json.dumps(dict(archive=target.name,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),bytes=target.stat().st_size,full_G0_pass=False,raw_trajectory_MAT_included=False),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'status':state['status'],'checks':count,'archive':target.name,'official_installation_changed':False},ensure_ascii=False))
