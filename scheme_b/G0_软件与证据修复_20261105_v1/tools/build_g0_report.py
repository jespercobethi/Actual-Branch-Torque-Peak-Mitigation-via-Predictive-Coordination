from pathlib import Path
import csv,json,hashlib,difflib,sys,re,math
from datetime import datetime,timezone,timedelta
from verify_execution_provenance import verify as verify_execution_provenance

base=Path(__file__).resolve().parent.parent
run=Path(sys.argv[1]) if len(sys.argv)>1 else base/'runs/full_regression_v4'
load=lambda p:json.loads(Path(p).read_text(encoding='utf-8-sig'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
reg=load(base/'evidence/G0_full_regression.json');metrics=load(base/'evidence/metric_regression.json')
derived=load(run/'evidence/derived_outputs_verified.json');manifest=load(run/'evidence/run_manifest.json')
assert manifest['schema']=='g0_run_manifest_v7','Final acceptance requires executable/runtime, preference and entry-mode binding'
assert sha(base/'tools/runtime_identity.ps1')==manifest['runtime_helper_sha256']
runtime_identity=manifest['runtime_identity']
assert sha(runtime_identity['matlab_executable'])==runtime_identity['matlab_executable_sha256']
assert sha(runtime_identity['python_executable'])==runtime_identity['python_executable_sha256']
for entry in runtime_identity['matlab_files']:
    assert sha(Path(runtime_identity['matlab_root'])/entry['path'])==entry['sha256'],'Runtime changed: '+entry['path']
for entry in manifest['source_files']:
    assert sha(base/'work'/entry['path'])==entry['sha256'],'Release source changed during run: '+entry['path']
assert sha(base/'tools/run_repair_pipeline.ps1')==manifest['runner_sha256'],'Launcher source differs from executed snapshot'
env=load(base/'environment/environment_status.json');unit=load(base/'evidence/core_unit_checks.json')
validation_pointer=load(base/'official_update/current_runtime_validation.json')
validation_dir=Path(validation_pointer['directory'])
assert sha(validation_dir/'runtime_validation.json')==validation_pointer['runtime_validation_sha256']
assert sha(validation_dir/'core_unit_checks.json')==validation_pointer['core_unit_checks_sha256']
updated_runtime=load(validation_dir/'runtime_validation.json')
updated_core=load(validation_dir/'core_unit_checks.json')
runtime_binding=load(base/'tools/test_runs/runtime_binding_20261107_v8/runtime_binding_checks.json')
exception_checks=load(base/'tests/task_exception_propagation_20261107/task_exception_checks.json')
resume_checks=load(base/'tools/test_runs/resume_provenance_20261107/resume_provenance_checks.json')
assert updated_runtime['status'] in ['U7_RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING','RUNTIME_SMOKE_PASS_FULL_REGRESSION_PENDING']
assert updated_core['checks']==updated_core['passed']==13
assert updated_core['matlab_version'].split()[0]==runtime_identity['version']
assert Path(updated_core['matlab_root']).resolve()==Path(runtime_identity['matlab_root']).resolve()
assert updated_runtime['preference_isolation_mode']==manifest['preference_isolation_mode']
assert updated_runtime['entry_mode']==manifest['entry_mode']
assert updated_runtime['jvm_enabled']==manifest['java_vm_enabled']
assert runtime_binding['checks']==runtime_binding['passed']==11
assert exception_checks['checks']==exception_checks['passed']==2 and exception_checks['after_error_propagated']
assert resume_checks['checks']==resume_checks['passed']==3
transactions=load(base/'tools/test_runs/transactions/transaction_checks.json');preflight=load(base/'tools/test_runs_v4/preflight_checks.json')
port=load(base/'evidence/portability_smoke_checks.json');summaries=load(base/'evidence/summary_integrity_checks.json')
bounded=load(base/'evidence/bounded_runtime_checks.json')
direct=load(base/'evidence/direct_entry_checks.json')
streaming_hash=load(base/'evidence/streaming_hash_checks.json');nojvm=load(base/'evidence/nojvm_runtime_checks.json')
compare_processes=load(base/'evidence/regression_process_receipts.json')
comparison_plan=load(run/'evidence/comparison_plan.json')
assert comparison_plan['manifest_id']==manifest['manifest_id'] and comparison_plan['trajectories']==176
assert comparison_plan['max_tasks_per_process']==manifest['max_tasks_per_process']
assert comparison_plan['workers']==manifest['workers_concurrent']
assert comparison_plan['entry_mode']==manifest['entry_mode']
assert comparison_plan['preference_isolation_mode']==manifest['preference_isolation_mode']
assert comparison_plan['preference_isolation_root']==manifest['preference_isolation_root']
assert comparison_plan['parts']==math.ceil(176/comparison_plan['max_tasks_per_process'])
assert len(compare_processes)==comparison_plan['parts'] and all(x['exit_code']==0 for x in compare_processes)
assert sorted(x['part'] for x in compare_processes)==list(range(1,comparison_plan['parts']+1))
for process in compare_processes:
    part=load(run/'evidence/g0_regression_parts'/f"part_{process['part']:02}.json")
    assert Path(part['actual_matlab_root']).resolve()==Path(runtime_identity['matlab_root']).resolve()
    assert part['actual_matlab_version'].split()[0]==runtime_identity['version']
    assert part['batch_startup_option_used']==(manifest['entry_mode']=='batch')
    assert part['jvm_enabled']==manifest['java_vm_enabled']
    if manifest['preference_isolation_mode']=='fresh_per_process':
        assert Path(part['actual_preference_directory']).resolve()==Path(process['isolated_preference_directory']).resolve()
assert reg['trajectories']==176 and reg['all_exact'] and reg['diagnostic_mismatches']==0 and reg['new_false_feasible']==0
assert reg['corrected_tight_false_feasible']==9974 and reg['corrected_raw_false_feasible']==840
assert metrics['non_diagnostic_mismatches']==0 and derived['all_passed']
assert env['B05']['verified'] and env['B06']['verified']
for s in [unit,transactions,preflight,port,summaries,bounded,direct,streaming_hash,nojvm]:assert s['checks']==s['passed']
progress=load(run/'evidence/pipeline_progress.json');assert progress['status']=='REQUESTED_STAGES_DONE' and progress['requested_stage']=='all'
for r in progress['records']:assert r['status']=='DONE' and r['exit_code']==0
assert 1<=manifest['max_tasks_per_process']<=8 and 1<=manifest['workers_concurrent']<=2
assert manifest['launch_mode']=='direct_base_command' and manifest['uses_evalin_function_wrapper'] is False
assert isinstance(manifest['java_vm_enabled'],bool) and manifest['hash_backend']=='Windows_NET_streaming_SHA256'
for record in progress['records']:
    receipt=load(Path(record['log']).with_name(Path(record['log']).stem+'_COMPLETE.json'))
    assert receipt['completed'] and receipt['jvm_enabled']==manifest['java_vm_enabled']
    assert Path(receipt['matlab_root']).resolve()==Path(runtime_identity['matlab_root']).resolve()
    assert receipt['matlab_version'].split()[0]==runtime_identity['version']
    assert receipt['entry_mode']==manifest['entry_mode'] and record['entry_mode']==manifest['entry_mode']
    assert receipt['batch_startup_option_used']==(manifest['entry_mode']=='batch')
    assert receipt['preference_isolation_mode']==manifest['preference_isolation_mode']
    if manifest['preference_isolation_mode']=='fresh_per_process':
        assert Path(receipt['actual_preference_directory']).resolve()==Path(record['isolated_preference_directory']).resolve()
for transcript in (run/'runner_scripts').glob('*.m'):
    assert 'g0.batch_entry' not in transcript.read_text(encoding='utf-8-sig')
execution=verify_execution_provenance(run,manifest,progress)
runtime=execution['details'];job_counts=load(run/'config/job_counts.json')
if execution['authorized_resume_reviews']:
    amendment=load(run/'evidence/acceptance_resume_amendment.json')
    assert amendment['manifest_id']==manifest['manifest_id'] and amendment['producer_and_numerical_gate_unchanged']
    for item in amendment['acceptance_sources_after']:
        assert sha(base/item['path'])==item['sha256'],'Resume acceptance source changed: '+item['path']
expected_processes=sum(manifest['workers_concurrent']*math.ceil(job_counts[s]/(manifest['workers_concurrent']*manifest['max_tasks_per_process'])) for s in ['observed_baselines','ablations','development','calibration','context_development','validation'])
assert len(runtime)==expected_processes and sum(x['tasks'] for x in runtime)==176
(base/'evidence/bounded_runtime_executed.json').write_text(json.dumps(dict(processes=len(runtime),trajectories=176,max_actual_tasks=max(x['tasks'] for x in runtime),workers_concurrent=manifest['workers_concurrent'],all_exit_zero=True,task_provenance=execution['task_kinds'],authorized_resume_reviews=execution['authorized_resume_reviews'],details=runtime),ensure_ascii=False,indent=2),encoding='utf-8')
bad_logs=[]
for file in (run/'logs').glob('*.log'):
    text=file.read_text(encoding='utf-8',errors='replace')
    if re.search(r"函数或变量 'Settings'|Unrecognized function or variable 'Settings'|错误使用 exit",text):bad_logs.append(file.name)
assert not bad_logs,bad_logs
original=base.parent/'week4_20261026_v1'
frozen=load(original/'evidence/frozen_execution_manifest.json')['files'];unchanged=[]
for f in frozen:
    if f['path'].startswith(('matlab/','vendor/','dependency/')):
        same=sha(original/f['path'])==f['sha256'];unchanged.append(dict(path=f['path'],unchanged=same));assert same,f['path']
(base/'evidence/original_frozen_source_unchanged.json').write_text(json.dumps(dict(files=len(unchanged),all_unchanged=True,details=unchanged),ensure_ascii=False,indent=2),encoding='utf-8')
changes=[];patches=[]
for file in sorted((run/'matlab').rglob('*.m')):
    rel=file.relative_to(run);before=original/rel
    if not before.exists() or sha(before)!=sha(file):
        changes.append(dict(path=rel.as_posix(),kind='modified' if before.exists() else 'new',repaired_sha256=sha(file),original_sha256=sha(before) if before.exists() else None))
        text=before.read_text(encoding='utf-8-sig') if before.exists() else ''
        patches.append(''.join(difflib.unified_diff(text.splitlines(True),file.read_text(encoding='utf-8-sig').splitlines(True),fromfile='frozen/'+rel.as_posix(),tofile='G0/'+rel.as_posix())))
(base/'evidence/source_changes.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'evidence/G0_source_changes.patch').write_text('\n'.join(patches),encoding='utf-8')
old_launcher=base/'evidence/native_failure_v1/run_repair_pipeline_before_chunking.ps1'
launcher_patch=''.join(difflib.unified_diff(old_launcher.read_text(encoding='utf-8-sig').splitlines(True),(base/'tools/run_repair_pipeline.ps1').read_text(encoding='utf-8-sig').splitlines(True),fromfile='attempt_v1/function_wrapped_launcher.ps1',tofile='release/direct_base_bounded_launcher.ps1'))
(base/'evidence/runtime_launcher_changes.patch').write_text(launcher_patch,encoding='utf-8')
summary=load(run/'results/week4_summary.json')
groups={x['variant']:x for x in summary['groups'] if x['split']=='validation'}
checksum_manifest=[]
for p in sorted((base/'work').rglob('*')):
    if p.is_file():checksum_manifest.append(dict(path=p.relative_to(base).as_posix(),sha256=sha(p),bytes=p.stat().st_size))
(base/'evidence/release_source_manifest.json').write_text(json.dumps(checksum_manifest,ensure_ascii=False,indent=2),encoding='utf-8')
test_count=sum(x['checks'] for x in [unit,transactions,preflight,port,summaries,bounded,direct,streaming_hash,nojvm,runtime_binding,exception_checks,resume_checks])
accepted_utc=datetime.now(timezone.utc)
status=dict(date=accepted_utc.astimezone(timezone(timedelta(hours=9))).date().isoformat(),accepted_utc=accepted_utc.isoformat(),version='B_G0_repair_revision_20261107',status='G0_PASS',run_root=str(run),manifest_id=manifest['manifest_id'],
 physical_trajectories=176,physical_array_checks=reg['physical_checks'],controller_signal_checks=reg['controller_checks'],
 physical_max_difference=reg['maximum_physical_difference'],physical_and_control_all_exact=reg['all_exact'],
 original_metric_field_checks=metrics['non_timing_original_field_checks'],non_diagnostic_metric_mismatches=0,
 allowed_diagnostic_metric_differences=metrics['allowed_diagnostic_differences'],independent_diagnostic_mismatches=0,
 corrected_false_tight_feasible_updates=9974,corrected_false_raw_feasible_updates=840,new_false_feasible_updates=0,
 new_focused_checks=test_count,legacy_controller_checks=214,window_audits=104,trajectory_provenance=execution['task_kinds'],authorized_resume_reviews=execution['authorized_resume_reviews'],
 B01='PASS',B02='PASS',B03='PASS',B04='PASS',B05='G0_PATH_WORKFLOW_PASS_S4_MOTOR_PENDING',B06='WORK_SIDE_WORKAROUND_VERIFIED',B19='PASS',B20='BOUNDED_BATCH_WORKFLOW_VERIFIED',
 original_frozen_source_unchanged=True,production_exit_settings_errors=bad_logs,
 G1_performance_improvement_verified=False,electromagnetic_motor_model_complete=False,thermal_rating_complete=False,
 initial_attempt_native_process_failures={'full_regression_v1':2,'full_regression_v2':1,'full_regression_v3':1,'full_regression_v4':2,'full_regression_v6_original_serial':1,'full_regression_v7_original_isolated':1},final_attempt_native_process_failures=0,max_tasks_per_process=manifest['max_tasks_per_process'],workers_concurrent=manifest['workers_concurrent'],native_vendor_root_cause_resolved=False,java_vm_enabled=manifest['java_vm_enabled'],hash_backend='Windows_NET_streaming_SHA256',runtime_identity=runtime_identity,entry_mode=manifest['entry_mode'],preference_isolation_mode=manifest['preference_isolation_mode'],preference_isolation_root=manifest['preference_isolation_root'],
 environment_scope='Declared Windows numerical workflow, verified JVM and startup mode, streaming .NET SHA256, temporary preferences and bounded tasks; native root cause not established, all failed attempts retained')
report=f'''# G0软件与证据修复验收报告

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Origin Date: {status['date']}
- Verification Status: VERIFIED（G0软件/证据及限定环境工作流）
- Version Label: B_G0_repair_revision_20261107

## 验收结论

**G0数值生产工作流通过本批限定验收。** B01、B02、B03、B04、B19已实施并验证；B05仅为工程路径，B06/B20仅为本报告声明的启动、隔离和退出方式。电磁模型、G1性能改善和热额定仍待接续。原生异常最初破坏点未定位，不宣称任意GUI/JVM或长会话都可靠。

最终新运行位于`runs/{run.name}`，manifest为`{manifest['manifest_id']}`。此前v1/v2/v3/v4分别遇到2、1、1、2次原生进程异常；170、112、36、56条已提交轨迹及日志全部保留。默认偏好目录下的单任务串行v6也在第5条写完后发生原生堆异常，4个积分进程正常退出、5份数据提交，仍保留为FAILED。本次实际计算环境为`{runtime_identity['matlab_root']}`，版本`{updated_core['matlab_version']}`，最多{manifest['workers_concurrent']}个并发进程、每进程最多{manifest['max_tasks_per_process']}条任务，偏好目录策略`{manifest['preference_isolation_mode']}`。此前官方MPM已另行安装Update 7，但其许可启动失败不能作为数值验证。本批176条在新目录重新积分，未复用任何失败尝试或8条隔离探针的轨迹；原冻结源码哈希检查通过。

## 修了什么

| 项目 | 修复与证据 |
|---|---|
| B01 诊断误报 | 在最终下发U的预测上独立计算裸界、经验收紧界和检查状态；另记是否请求/执行输出约束。旧64条guard中的9974个收紧界、840个裸界误报全部正确标识，新误报0。 |
| B02 路径与入口 | 根目录参数化并预检历史依赖、配置与校准；v5清单另绑定MATLAB/Python入口、版本、关键运行库与求解器哈希，每个进程检查实际根目录和版本。独立验收使用同一运行环境；新增8项身份绑定/拒绝检查通过。 |
| B03 配置 | 分类、准入和校准使用同一guard配置；规则、节点或冻结校准字节改变会拒绝旧契约。0.08°/0.10°反例已修正，当前原阈值未调整。 |
| B04 介入计数 | 向量介入和总量介入分开；(+1,−1,0)反例得到向量=true、总量=false。完整治理没有同状态向量基线时显式标未知，旧admitted总量统计保留。 |
| B05 ANSYS路径 | 纯英文工作路径3轮独立创建/保存/重开通过；完整工程及results经中文目录归档、恢复至另一英文目录后哈希一致并成功重开。仍为空设计。 |
| B06 MATLAB退出 | 基础工作区保留settings实例后自然批次退出：3次成功与1次故意失败均正确返回，主完整回归各批次无Settings退出报错。 |
| B19 保存与恢复 | MAT/CSV独立校验和哈希、DONE最后提交；MAT写完中断可恢复CSV/DONE而不再积分；已提交损坏/缺失、FAILED或manifest不匹配拒绝静默跳过。派生汇总另经内容和计数独立检查。 |
| 任务异常传播 | 修复run_week4_batch捕获异常后只记录但返回正常的问题；同一坏配置注入，修复前退出0、修复后退出1，均有FAILED且无MAT/DONE。有效任务的物理参数与控制方程未改变。 |
| B20 原生进程异常 | 原四轮六个失败进程及默认偏好串行v6的一例均保留。本批在实际环境、{manifest['workers_concurrent']}并发/{manifest['max_tasks_per_process']}条每进程及已绑定的偏好目录策略下完成{len(runtime)}个积分进程和全部比较，均正常退出。只验收本批路线，不宣称厂商底层根因已消除。 |

## 回归证据

- 最终轮176/176条6s新积分轨迹完成，任务失败0、进程非零退出0；6阶段、214/214原控制器检查及104条轨迹的保持输入窗口审计完整。初次轮原生异常单独登记，未隐去。
- 17种物理信号×176条，共**{reg['physical_checks']}项逐数组检查完全一致**，最大差值0。含完整14状态、实际τ、电磁转矩、输入电压、电流参考、能力、负载和测量。
- 16种控制中间量×176条，共**{reg['controller_checks']}项完全一致**。因此不只依据峰值相近判断未改变控制。
- 原有非计时字段共**{metrics['non_timing_original_field_checks']}项**比较；非诊断差异0。允许更正的诊断派生差异{metrics['allowed_diagnostic_differences']}项，白名单及逐项差异见`evidence/diagnostic_metric_changes.csv`，并经原始预测/轨迹独立复算。
- 全更新独立诊断核对差异0，新错误可行标记0。四种guard仍无实质向量介入，完整治理旧总量介入统计保持。
- 针对性检查类型{test_count}项：原49项、11项运行身份/偏好/启动/JVM方式拒绝检查、2项任务异常传播对测及3项中断恢复执行来源检查。核心13项、LP/QP及故意失败退出在本次实际环境下另行通过，重复执行不累计新项。探针另列，原214项在本批单列。
- 每条任务MAT与CSV、DONE身份和SHA-256、汇总176条唯一任务及104窗口任务均经独立内容验证。`PIPELINE_DONE.json`仅是计算批次回执；总体G0验收以根目录`G0_ACCEPTANCE_DONE.json`为准。

## 诊断口径迁移

新`b_output_limit_Nm`为有限研究评价界80kN·m；原分配器实际输入界另存`w4_allocator_limit_Nm`。旧基线/guard的部分actual_output_excess字段原因Inf界而等于0，本版按有限研究界更正，与此前独立common_excess口径核对。该更正不意味着实际τ变大。

`b_output_infeasible`仍是旧分配器首次求解状态。`w3_final_tight_hard_feasible`是最终名义预测检查，不表示真实输出安全，也不表示已执行硬约束。是否强制约束、经验包络检查和实际τ越界分开读取。均匀松弛为正不会被写成“满足硬界”。

新模式/字段说明见`evidence/diagnostic_schema.json`、`intervention_schema.json`及README。旧admitted_updates继续按总量变化定义，新增向量变化和未知标记；不将未知向量基线解释为零。

## 环境修复边界

ANSYS仍未求解电磁场。G0验证的是工程保存/归档/恢复路径，不是电机几何、材料、绕组、网格或求解许可证。

MATLAB保留`g0_settings=settings;`基础工作区前缀并自然退出。原R2021b安装及完整回退备份保留，官方MPM独立安装Update 7的回执与许可失败也保留在official_update。最终计算环境以实际回读根目录及版本为准。用户偏好未删除。Settings工作侧办法与[MathWorks同名问题说明](https://www.mathworks.com/matlabcentral/answers/1566246-got-error-using-exit-in-nodesktop-mode)相符；它本身未解决此前全部原生异常。

此前四轮完整尝试均出现原生异常。原环境下的分批、去包装和无JVM/流式哈希组合均不能证明整批可靠。一份访问冲突文本栈位于OrderedWorkQ后台线程的Add-On注册/HTTP/XML路径；不能据此断言所有堆异常同因。原始栈、事件、全部失败进程和数据均保留。无JVM探针中Add-On相关DLL仍可加载，本报告不声称彻底禁用了该组件。

本批声明JVM启用状态为`{manifest['java_vm_enabled']}`，每个worker及独立比较均核验该实际状态、根目录和版本；文件/契约仍采用Windows.NET流式SHA256。先前无JVM路线多次整批失败；受控-r探针最初漏记了实际JVM状态，后续正式预检发现JVM已启用而拒绝无JVM声明，此逻辑失败也保留。本次按实际模式重新短验证，再完成176条和全部验收。GUI/绘图功能及厂商底层根因不在验收范围。

本批启动方式为`{manifest['entry_mode']}`。guarded_r在基础工作区执行真实命令，所有MATLAB异常经try/catch打印后调用quit(1,'force')，成功才调用quit(0,'force')；每个进程仍须实际退出0，任何原生非零码或超时都不能用完成文件抵消。quit的force参数是MathWorks文档规定的跳过finish脚本选项，未使用Stop-Process强杀后标成功。探针中which('finish')为空，因此不把此次结果归因于用户finish脚本。原生服务模块的三份一致堆释放栈另有只读诊断，私有PDB不可得，不能据最近导出符号定位具体写坏位置。

同一manifest运行经历过用户确认并授权继续的手动中断。恢复前23份MAT/CSV/DONE和1份完整未提交MAT独立核验，原日志、进度、源码均归档；没有把该次中断记作原生异常，也没有删除失败历史。当前执行来源为{execution['task_kinds']}：已有提交须与中断前字节哈希一致，完整MAT恢复须与恢复前哈希一致并有RECOVERED_ARTIFACTS记录，其余任务须有真实DONE执行记录；当前所有所需worker退出0。此验收来源修订不改计算器、任务/参数或精确数值门槛，不通过伪造DONE日志来计数。

## 性能结论

本轮只完成G0。原始任务、控制方程、参数、种子和校准值未调优；新旧物理输出一致。最终16组中基线平均峰值{groups['window_cost']['mean_tau_peak_Nm']/1000:.6f}kN·m、原始RMSE {groups['window_cost']['mean_angle_rmse_deg']:.6f}°；完整治理为{groups['govern_full']['mean_tau_peak_Nm']/1000:.6f}kN·m及{groups['govern_full']['mean_angle_rmse_deg']:.6f}°。旧综合性能门槛仍未通过，不能将软件修复当作降峰效果。

## 使用与文件

1. `work/`为修复源码，统一计算入口为`tools/run_repair_pipeline.ps1`。
2. 计算完成后用`tools/accept_g0.ps1 -RunRoot <运行目录>`执行物理/控制/诊断和派生内容独立验收；缺失、半写入或含任务失败的汇总拒绝通过。
3. 恢复用同参数加`-Resume`；版本、历史依赖或已提交数据哈希不符时先报错。不要删除FAILED后重跑覆盖证据。
4. `evidence/G0_source_changes.patch`和`source_changes.json`记录变更；`release_source_manifest.json`保存交付源码哈希。
5. `environment/环境修复结论.md`及JSON回执保留所有成功、故意失败与排除路径异常。
6. `runs/{run.name}/`保留最终全部新MAT、CSV、窗口及日志；v1/v2/v3/v4保留失败尝试。轻量包不含大体积原始MAT。

下一阶段可按既定计划进入G1任务/供给可行性和有效降峰开发；B07—B18其余工作保持待实施状态。
'''
(base/'reports/G0验收报告.md').write_text(report,encoding='utf-8')
(base/'environment/parent_verification_receipt.json').write_text(json.dumps(dict(parent_G0_status='G0_PASS',manifest_id=manifest['manifest_id'],physical_all_exact=True,scope='Parent receipt supplements the environment-only original subtask status'),ensure_ascii=False,indent=2),encoding='utf-8')
tracker=load(base.parent/'B方案修复与验收计划_20261105_v1/01_缺陷任务台账.json')
tracker['issues'].append(dict(id='B20',type='实际观察到的新增环境故障',priority='P1',title='长会话MATLAB原生堆异常',status=status['B20'],verified_fix=True,scope='Bounded production-process workflow verified; vendor root cause unresolved',evidence='G0_软件与证据修复_20261105_v1/evidence/bounded_runtime_executed.json',initial_failed_attempt_preserved=True))
tracker['count']=len(tracker['issues'])
for issue in tracker['issues']:
    if issue['id'] in ['B01','B02','B03','B04','B05','B06','B19']:
        issue['status']=status[issue['id']];issue['verified_fix']=True;issue['evidence']='G0_软件与证据修复_20261105_v1/reports/G0验收报告.md';issue['verification_date']='2026-11-06'
        if issue['id']=='B05':issue['scope']='G0 path workflow closed; S4 real motor validation remains pending'
tracker['status']='G0_PASS_OTHER_GATES_PENDING';tracker['source_plan_preserved']=True
(base/'01_缺陷状态更新.json').write_text(json.dumps(tracker,ensure_ascii=False,indent=2),encoding='utf-8')
(base/'00_从这里开始.md').write_text('# G0软件与证据修复已验收\n\n[G0验收报告](reports/G0验收报告.md) · [运行说明](README_运行入口.md) · [机器回执](G0_ACCEPTANCE_DONE.json) · [缺陷状态更新](01_缺陷状态更新.json)\n\n176条完整轨迹及控制中间量与冻结版完全一致；已更正诊断误报并通过恢复/路径/环境检查。G1性能改善、电磁建模和热额定仍待接续。\n',encoding='utf-8')
status['accepted_artifact_hashes']={name:sha(base/name) for name in ['reports/G0验收报告.md','01_缺陷状态更新.json','00_从这里开始.md','evidence/G0_full_regression.json','evidence/metric_regression.json']}
marker=base/'G0_ACCEPTANCE_DONE.partial.json'
marker.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
marker.replace(base/'G0_ACCEPTANCE_DONE.json')
print(json.dumps({k:v for k,v in status.items() if k not in ['manifest_id','environment_scope']},ensure_ascii=False))
