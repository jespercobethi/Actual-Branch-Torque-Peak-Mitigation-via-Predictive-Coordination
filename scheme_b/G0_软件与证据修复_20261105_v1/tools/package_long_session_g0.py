from pathlib import Path
from datetime import datetime,timezone
import json,hashlib,zipfile,sys

base=Path(__file__).resolve().parent.parent
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
accepted=read(base/'G0_ACCEPTANCE_DONE.json');assert accepted['status']=='G0_PASS'
run=Path(accepted['run_root'])
assert accepted['required_and_actual_exit_codes']==[0,0,0,1]
for name,digest in accepted['accepted_artifact_hashes'].items():assert sha(base/name)==digest
for name,digest in accepted['accepted_run_evidence_hashes'].items():assert sha(run/name)==digest
current=dict(status='G0_PASS',acceptance_scope=accepted['acceptance_scope'],acceptance_marker='G0_ACCEPTANCE_DONE.json',
             accepted_utc=accepted['accepted_utc'],run_root=str(run),required_and_actual_exit_codes=[0,0,0,1],
             legacy_short_process_route_supported=False,native_vendor_initial_corruption_point_identified=False,
             control_performance_improved=False,electromagnetic_geometry_complete=False,thermal_rating_complete=False,
             checked_utc=datetime.now(timezone.utc).isoformat())
(base/'G0_CURRENT_STATUS.json').write_text(json.dumps(current,ensure_ascii=False,indent=2),encoding='utf-8')
partial=read(base/'G0_PARTIAL_STATUS.json')
history=base/'reports/历史阶段状态_退出验收通过前_20261107.json'
if not history.exists():history.write_text(json.dumps(partial,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'G0_PARTIAL_STATUS.json').write_text(json.dumps(dict(status='SUPERSEDED_BY_G0_ACCEPTANCE_DONE',full_G0_pass=True,
    acceptance_scope=accepted['acceptance_scope'],current_status='G0_CURRENT_STATUS.json',historical_partial_snapshot='reports/历史阶段状态_退出验收通过前_20261107.json'),ensure_ascii=False,indent=2),encoding='utf-8')
readme='''# 已验收的G0生产入口

**G0已在声明的原MATLAB长会话生产/复核入口下通过。** 当前状态G0_CURRENT_STATUS.json，权威回执G0_ACCEPTANCE_DONE.json，报告reports/G0验收报告_长会话入口_20261107.md。

本入口使用原E:/matlab R2021b，JVM启用，独立英文偏好目录，一个完整-batch长会话生成176轨迹、214检查、104窗口，Python独立核对全部数组和指标后自然退出；再用两个独立长会话完整只读比对176对轨迹，最后做故意错误退出测试。实际OS退出序列必须为[0,0,0,1]，不以完成文件抵消非零或超时。原数值、任务、参数、校准和性能门槛不变。

入口tools/run_long_session_exit_gate.ps1；协议docs/G0长会话退出验收协议_20261107.md。该冻结版本固定本轮路径并拒绝覆盖。下一轮应新建输出与偏好目录并冻结新计划，不能删除旧FAILED或覆写旧数据。原始新MAT/CSV位于回执run_root/results；轻量包不含大体积结果MAT。

旧短进程驱动保留为诊断/历史，**不是已验收生产入口**。三份原生堆异常栈和XML访问异常仍保留，不宣称厂商初始写坏位置已经定位或任意MATLAB GUI/退出方式可靠。此前v10只通过数值子验收的记录不改写为通过，本轮重新生成并捕获真实退出。

任务内部异常现在记录FAILED并rethrow；故障注入已验证旧0/新1且无伪MAT/DONE。恢复来源审计区分新积分、既有提交哈希复核和完整MAT恢复，数值/数据门槛不变。

控制性能没有改善。G1有效降峰、电磁几何、真实ANSYS电机/场求解和热额定仍需另行完成。
'''
(base/'README_运行入口.md').write_text(readme,encoding='utf-8')
index=base.parent/'00_全部数据从这里开始.md'
lines=index.read_text(encoding='utf-8-sig').splitlines();updated=[];replaced=False
for line in lines:
    if line.startswith('2026-11-07：') and 'G0' in line:
        line='2026-11-07：[G0长会话入口验收报告](G0_软件与证据修复_20261105_v1/reports/G0验收报告_长会话入口_20261107.md)已完成；176新轨迹、214检查、104窗口、精确数组/指标及真实退出[0,0,0,1]通过。旧短进程路线仍不支持，控制性能/电磁/热目标保持待完成。';replaced=True
    updated.append(line)
if not replaced:updated.insert(2,'2026-11-07：G0长会话生产入口已验收，见G0目录权威回执及报告。')
index.write_text('\n'.join(updated)+'\n',encoding='utf-8')
archive_name=sys.argv[1] if len(sys.argv)>1 else 'G0_长会话入口完整验收通过_源码证据_20261107.zip'
assert Path(archive_name).name==archive_name
target=base/archive_name
if target.exists():raise RuntimeError('Preserve an existing accepted delivery archive')
files=[]
def add(folder,allowed=None):
    for p in folder.rglob('*'):
        if not p.is_file() or '.venv' in p.parts or '__pycache__' in p.parts:continue
        if p.name.endswith(('.raw.txt','.raw.log','.lock','.tmp','.partial')) or p.suffix in ['.dmp','.lic','.exe','.dll']:continue
        if p.name=='prior_access_violation_background_addons_stack.txt':continue
        if allowed is None or p.suffix in allowed:files.append(p)
for folder in ['work','reports','evidence','environment','docs']:add(base/folder)
for folder in ['tools','tests']:files.extend(p for p in (base/folder).iterdir() if p.is_file() and p.suffix in ['.py','.ps1','.m'])
files.extend(p for p in base.iterdir() if p.is_file() and p.suffix in ['.md','.json'])
add(base/'diagnostics_20261107',{'.py','.json','.csv','.txt'})
add(base/'official_update',{'.json','.md','.ps1','.m','.csv','.log','.txt'})
for folder in ['matlab','config','vendor','dependency','runner_scripts','evidence','logs']:add(run/folder)
add(run/'results',{'.csv','.json','.txt'})
files.append(run/'build_week4_summary.py')
for p in [base/'tools/test_runs/transactions/transaction_checks.json',base/'tools/test_runs_v4/preflight_checks.json',base/'tools/test_runs/runtime_binding_20261107_v8/runtime_binding_checks.json',base/'tests/task_exception_propagation_20261107/task_exception_checks.json',base/'tools/test_runs/resume_provenance_20261107/resume_provenance_checks.json']:files.append(p)
entries=[dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(set(files))]
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for item in entries:archive.write(base/item['path'],item['path'])
    archive.writestr('PACKAGE_MANIFEST.json',json.dumps(entries,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    for item in entries:assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256']
receipt=dict(archive=target.name,sha256=sha(target),bytes=target.stat().st_size,files=len(entries),G0_pass=True,
             acceptance_scope=accepted['acceptance_scope'],raw_result_MATs_included=False,raw_result_directory=str(run/'results'))
(base/'G0通过交付包校验_20261107.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=True))
