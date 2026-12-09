from pathlib import Path
import json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
control=read('reports/control_development_audit.json');assert control['new_trajectories']==72 and control['unique_development_tasks']==32
t=next(x for x in control['variants'] if x['variant']=='task_first_minimax')
linear=read('em/working_point_receipt.json');nonlinear=read('em/nonlinear_library_receipt.json')
thermal=read('thermal/library_v2/thermal_checks_with_periodic.json')
latency=read('benchmark/latency_10000.json');protection=read('evidence/protection_module_checks.json');mapping=read('evidence/design_mapping_checks.json')
bridge=read('evidence/short_client_test_receipt.json');archive=read('em/archive_reopen_receipt.json')
assert bridge['status']=='PASS_DECLARED_SHORT_CLIENT_BRIDGE' and archive['archive_bytes_unchanged']
for p in ['evidence/allocator_tests_process.json','evidence/development_round1_process.json','evidence/development_round2_process.json','evidence/development_extended_process.json','evidence/remaining_checks_process.json','evidence/em_nonlinear_library_process.json','evidence/em_archive_readback_process.json']:
    receipt=read(p);assert receipt['actual_exit_code']==0,p
for snapshot in ['development_round1_source_snapshot','development_round2_source_snapshot']:
    directory=ROOT/'evidence'/snapshot
    for item in json.loads((directory/'manifest.json').read_text(encoding='utf-8')):
        assert sha(directory/item['path'])==item['sha256'],item['path']
for item in read('evidence/development_extended_source_manifest.json'):
    assert sha(ROOT/item['path'])==item['sha256'],item['path']
for item in read('evidence/starting_source_hashes.json'):
    assert sha(ROOT/item['path'])==item['sha256']
for path,digest in nonlinear['source_hashes'].items():assert sha(ROOT/path)==digest,path
g0root=ROOT.parent/'G0_软件与证据修复_20261105_v1'
g0=json.loads((g0root/'G0_ACCEPTANCE_DONE.json').read_text(encoding='utf-8-sig'))
for path,digest in g0['accepted_artifact_hashes'].items():assert sha(g0root/path)==digest
for path,digest in g0['accepted_run_evidence_hashes'].items():assert sha(Path(g0['run_root'])/path)==digest
ids={
 'B06':('LEGACY_NATIVE_EXIT_OPEN_SHORT_CLIENT_BRIDGE_SMOKE_PASS','Original per-MATLAB-start/exit failure not repaired; four short clients and one worker exited as declared'),
 'B07':('TASK_SUPPLY_PRESERVING_CANDIDATE_IMPLEMENTED_G1_FAIL','Nominal static feasibility module and same-state total preservation implemented; original G1 target not achieved'),
 'B08':('NONZERO_VECTOR_INTERVENTION_VERIFIED_G1_FAIL','Actual candidate intervention exists; do not equate intervention count with a comprehensive gain'),
 'B09':('REGISTERED_CALIBRATION_NOT_RUN','24 calibration tasks remain untouched because method selection has not passed'),
 'B10':('LATENCY_MEASURED_PASS' if latency['target_met'] else 'LATENCY_TARGET_FAIL_NO_1MS_CLAIM','10000 warmed representative updates; every timing outlier retained'),
 'B11':('CONDITIONAL_PROTECTION_MODULE_TESTED_FULL_LOOP_PENDING','Controlled-zero-current model and event/task failure separation tested; not a DC-link/inverter model'),
 'B12':('NEW_CONDITIONAL_INPUT_CONTRACT_EXPLICIT_OLD_REFERENCE_UNRESOLVED','Single parallel path, three turns per coil, phase peak/RMS/resistance temperature explicit; original ambiguous reference not relabeled'),
 'B13':('REAL_CONDITIONAL_ANSYS_STATIC_MODEL_AND_FIELDS_COMPLETE_FULL_G2_OPEN','36 slots, 6 poles, 72 coil sides, 12 magnets, library B-H, actual field solves and mesh study; transient/loss/dq-map gates remain'),
 'B14':('GROUPED_MAPPING_MODULE_TESTED_ACCEPTED_EXPORT_OPEN','Grouped Rs/Ld/Lq/psi/J and dependent matrices mapped in explicitly conditional mode; unaccepted FE model refused by default'),
 'B15':('CONDITIONAL_LPTN_NUMERICS_PASS_REAL_RATING_OPEN','Geometry-linked mass/Rs(T), energy, periodic fixed point and independent ODE checks; losses/cooling/limits still assumptions'),
 'B16':('NOT_STARTED_ENTRY_GATES_NOT_MET','No four-combination or resource-fairness claims'),
 'B17':('DISJOINT_SEEDS_REGISTERED_32_DEVELOPMENT_TASKS_COMPLETE','32 development, 24 calibration, 80 validation, 16 stress registered; calibration/validation/stress not executed'),
 'B18':('SIGNED_ENERGY_LEDGER_COMPLETE_EFFICIENCY_OPEN','AC draw/return/loss/storage/load separated; no DC-link/system-efficiency claim'),
 'B20':('G0_LONG_ROUTE_PRESERVED_LEGACY_NATIVE_FAULT_OPEN','G0 frozen artifacts unchanged; no vendor native corruption root-cause claim')}
issues=[dict(id=i,status=v[0],scope=v[1]) for i,v in ids.items()]
nl=nonlinear['mesh_points'][-1]
status=dict(status='REMAINING_REPAIR_EXECUTED_WITH_OPEN_GATES',date_jst='2026-11-08',G0_pass_preserved=True,G1_pass=False,G2_full_pass=False,G3_real_rating_pass=False,all_defects_fixed=False,control_development=control,conditional_ANSYS_models_saved_and_reopened=True,nonlinear_static_mesh_target_met=nonlinear['conditional_static_flux_torque_mesh_target_met'],thermal_numerical_checks_passed=thermal['checks_passed'],legacy_native_short_MATLAB_route_fixed=False,short_client_bridge_status=bridge['status'],issues=issues)
(ROOT/'01_本轮缺陷状态.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
text=f'''# 方案B后续修复实测结果（2026-11-08）

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run
- Origin Date: 2026-11-08 (Asia/Tokyo)
- Verification Status: VERIFIED for the explicitly listed software/numerical checks; real machine ratings unverified
- Version Label: B_remaining_repair_20261108_v1

## 当前结论

已完成两轮方法开发、32个新开发任务共72条轨迹、真实条件性ANSYS电机模型与场求解、条件性热网络数值校核。**仍不能声明所有缺陷修复完成或G1/G2/G3总体通过。** 用户已确认暂无原工程/实物材料及热资料，本轮按条件性模型执行。已通过G0的原目录、回执、报告及关键证据哈希均保持一致。

## 控制性能

主候选K_T保持同状态基线总指令，增加名义弹性高频/动量低频互补估计、同状态电流指令峰值约束，以及预登记的56 kN·m名义预测峰值激活。控制器只使用测量、收到的能力报告、原始参考和名义数据。

| 项目 | 32组开发配对实测 |
|---|---:|
| 重载任务数 | {t['heavy_tasks']} |
| 重载平均配对峰值降幅 | {t['heavy_mean_peak_reduction_percent']:.6f}% |
| 全部任务平均配对峰值降幅 | {t['overall_mean_paired_peak_reduction_percent']:.6f}% |
| 单任务最坏峰值恶化 | {t['worst_peak_worsening_percent']:.6f}% |
| 单任务最坏原始RMSE恶化 | {t['worst_RMSE_worsening_percent']:.6f}% |
| 单任务最坏实际电流峰值恶化 | {t['worst_current_worsening_percent']:.6f}% |
| 单任务最坏能力份额RMS恶化 | {t['worst_share_worsening_percent']:.6f}% |
| 新增完成丢失 / 末端未稳定 / 原协议失败 | {t['new_completion_losses']} / {t['new_tail_settling_losses']} / {t['new_failures']} |
| 数值失败 | {t['numeric_failures']} |
| 实际向量介入更新 | {t['actual_vector_updates']} |
| 同状态基线总量最大残差 | {t['same_state_total_residual_max_Nm']:.3g} N·m |

5%重载平均降峰原门槛是否满足：**{t['heavy_5_percent_target_met']}**。D019的能力份额RMS增加5.204242%，也超过拟定5%限制；不以小幅降峰替代全面门槛。所有开发结果和不利任务保留。K_D首轮在D001电流增加4.2564%、D003峰值增加1.2475%，不能称全面改善。第二轮算法在剩余28个任务前冻结，未继续按结果改动。72条轨迹的独立物理指标/向量/能量检查共{control['independent_metric_checks']}项；重复基线另有{control['repeated_baseline_exact_array_comparisons']}个数组精确一致。独立统计单位为32个任务，不是72个独立样本。

24校准、80封存验证、16应力任务尚未执行。按原计划的进入条件，当前不启动封存验证，不把开发集收益写成独立验证。

## 在线耗时与运行入口

预热6000次后测10000次代表更新：p99={latency['p99_ms']:.6f} ms，最大={latency['max_ms']:.6f} ms，目标是否满足={latency['target_met']}。包含测量字段构建、原始参考求值、控制及在线诊断；固定传播矩阵离线预计算。全部调度离群值保留。这是桌面测时，不是硬件WCET；不保留未经满足的1 ms实时声明。

短客户端桥接的真实客户端退出码为[0,0,1,0]，分别对应求解探针、2501状态点仿真、预期逻辑异常、停止请求；同一个MATLAB工作进程自然退出0。此项只是新桥接入口的有限检查，**原来每条轨迹反复启停MATLAB的原生故障仍未修复，也没有重标为通过。**

## 真实ANSYS电机与电磁几何

两份均为有真实几何、材料和绕组的条件性Maxwell 2D工程，不再只是空工程：36槽、6极、72线圈侧、12磁体，叠长180 mm。假设采用每线圈3匝、单并联支路、星接，绕组系数0.9330127；槽形、磁体几何和接法不等同于师兄原机。线/相、峰值/RMS及20℃相电阻明确。

恒磁导率对照：ψ={linear['psi_pm_fundamental_Wb']:.9f} Wb，Ld增量={linear['Ld_incremental_H']:.9f} H，Lq增量={linear['Lq_incremental_H']:.9f} H；已区分PM扣除的表观电感。该线性模型的桥部不饱和，不能直接作为额定设计模型。

非线性版本使用本机RMxprt材料库39点DW465_50 B–H曲线。已登记源文件和曲线哈希，未冒称材料实物批次已辨识，也未把N38SHZ温度库条目当N38SH实物曲线。

- 空载磁链：{nonlinear['psi_no_load_Wb']:.9f} Wb；dq轴由空载相磁链计算，不凭机械角猜测。
- 80 A相峰值q轴电流、末级网格转矩：{nl['torque_Nm']:.6f} N·m。
- 三网格末两级转矩变化：{100*nonlinear['last_torque_relative_change']:.6f}%；磁链向量变化：{100*nonlinear['last_flux_vector_relative_change']:.6f}%；静态网格子目标满足={nonlinear['conditional_static_flux_torque_mesh_target_met']}。
- 转矩与简化dq磁链关系的绝对量差异：{100*nonlinear['torque_flux_abs_relative_difference']:.6f}%，未达到原拟定5%交叉核对目标。需诊断谐波、饱和及dq等效适用性，不能以静态网格通过替代独立场验证。

完整工程和原始场结果已复制到本目录em/ANSYS完整归档，再从英文路径恢复重开；88个几何对象、72个线圈、12磁体、3绕组、材料B–H和已求解转矩均回读核对。D盘归档字节在回读后仍与源清单一致。失败尝试、供应商报错、近零d轴转矩网格结果均保留。

完整G2仍缺：非线性同工作点dq增量/表观全图、旋转瞬态及时间步长收敛、铁耗/磁体损耗与温度特性、适用范围充分的独立对照。默认禁止将未通过设计导出门槛的参数替换主比较对象；显式条件性探索映射模块已核对Rs/Ld/Lq/ψ/J、共同惯量、能力换算和预测矩阵的一致重建。

## 条件性热验证

四节点热网络按同一非线性设计ID接入几何质量和20℃绕组电阻，包含Rs(T)。散热、比热、非铜耗、60 s周期/10 s通电工作制、40℃环境及120℃限值均为具名假设，不是实物热额定。

- 7项数值检查通过；能量平衡残差{thermal['energy_balance_residual_J']:.3g} J。
- 独立Radau积分器温度差{thermal['independent_Radau_comparison_max_C']:.3g}℃；步长对照{thermal['temperature_step_refinement_max_C']:.3g}℃。
- 120周期暂态未收敛的记录保留；另解周期固定点，闭合差{thermal['periodic_fixed_point_closure_C']:.3g}℃。
- 周期稳态各节点最高温度：{', '.join(f'{v:.4f}' for v in thermal['periodic_steady_max_C'])}℃（绕组、定子、转子/磁体、机壳）。
- 在给定冷却/非铜耗/120℃假设下的连续电流阈值仅为条件性计算，见thermal/library_v2/conditional_continuous_sensitivity.csv；无实测校准，不能称真实连续额定。

## 保护、能量与后续进入条件

名义静态持载预检和有锁存的零电流指令保护模块检查通过。真实电流仍按14状态动力学演化，不硬截断；保护触发保留为任务失败。模块还未集成全部策略的保护闭环，亦不包含逆变器二极管、母线再生和真实机械保护验收。带符号交流能量、正向取能、回馈、损耗、储能变化和负载做功已分列；不以负交流能量或失败任务宣称节能。

下一步依赖：先解决G1的降峰/份额/任务冲突及耗时，再冻结合法候选与新校准；电磁侧补齐非线性工作点图和瞬态/损耗收敛，之后才回填主对象并展开公平四组合。实际热额定还需真实工作制、冷却、温限及实测留出温升。本轮不改写原G0通过回执，也不把这些开放项记成完成。

## 文件入口与来源

- reports/control_development_audit.json、paired_development.csv、energy_ledger.csv：全部配对与失败。
- em/working_point_receipt.json、nonlinear_library_receipt.json、archive_reopen_receipt.json：真实场求解及归档复核。
- benchmark/latency_10000.json、evidence/protection_module_checks.json、evidence/design_mapping_checks.json：实现边界。
- 01_本轮缺陷状态.json：B06—B20逐项进展。
- config、evidence、logs、results：配置、源码清单、回执、全部新轨迹。

API依据：[ANSYS Maxwell2d](https://aedt.docs.pyansys.com/version/stable/API/_autosummary/ansys.aedt.core.maxwell.Maxwell2d.html)、[绕组定义](https://aedt.docs.pyansys.com/version/stable/API/_autosummary/ansys.aedt.core.maxwell.Maxwell2d.assign_winding.html)。材料数值来自本机已安装库，实际采用条目与哈希见em/material_library_receipt.json。
'''
(ROOT/'00_修复结果与剩余边界.md').write_text(text,encoding='utf-8')
(ROOT/'reports/final_integrity_checks.json').write_text(json.dumps(dict(status='PASS_FOR_DECLARED_REPAIR_DELIVERY',original_G0_certified_hashes_unchanged=True,starting_source_files_unchanged=len(read('evidence/starting_source_hashes.json')),both_development_snapshots_verified=True,extended_source_hashes_verified=True,nonlinear_sources_verified=True,all_expected_process_exits_zero=True,all_gates_passed=False),indent=2),encoding='utf-8')
print(json.dumps(dict(status=status['status'],control=t,nonlinear_static_mesh_target_met=status['nonlinear_static_mesh_target_met'],report='00_修复结果与剩余边界.md'),ensure_ascii=True))
