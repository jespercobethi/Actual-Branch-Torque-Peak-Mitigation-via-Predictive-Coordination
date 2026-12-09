from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
    assert not (ROOT/'OPTIMIZATION_STATUS.json').exists(),'Preserve an existing final report'
    native=read('reports/native_runtime_acceptance.json');mon=read('reports/numerical_monitor_independent_audit.json');dev=read('reports/development_families_independent_audit.json');dq=read('em/dq_map_receipt.json');field=read('em/verified_loaded_receipt_v6.json')
    thermal=read('thermal/fill_optimization_field/thermal_optimization_receipt.json');margin=read('thermal/fill_optimization_field/thermal_margin_summary.json')
    assert field['status']=='VERIFIED_CURRENT_CONDITIONAL_ROTATING_FIELD_STUDY_COMPLETE'
    assert read('evidence/verified_loaded_v6_process.json')['actual_exit_code']==0
    assert read('evidence/numerical_readback_process.json')['actual_exit_code']==0
    assert read('evidence/native_runtime_verified_process.json')['actual_exit_code']==0
    for item in read('evidence/monitor_frozen.json')['files']:assert sha(ROOT/item['path'])==item['sha256'],item['path']
    q={p['name']:p for p in field['points']};fine=q['B6_Q80_MeshFine'];no=q['B4_NoLoad']
    em_gates=dict(local_incremental_step=q is not None and dq['finite_difference_step_relative_change']<=.03,
        local_incremental_reciprocity=dq['cross_reciprocity_relative_residual']<=.05,local_incremental_positive_definite=dq['local_matrix_positive_definite'],
        actual_three_phase_current_verified=all(max(p['actual_current_reference_max_difference_A'].values())<1e-5 for p in field['points'][1:]),
        periodicity_verified=all(p['periodicity_check']['passed'] for p in field['points'][1:]),time_torque=field['time_torque_relative_change']<=.02,
        mesh_torque=field['mesh_torque_relative_change']<=.02,time_mesh_losses=all(v['time']<=.05 and v['mesh']<=.05 for v in field['loss_relative_changes'].values()),
        field_vs_geometry_active_R=fine['active_copper_resistance_relative_difference']<=.05,rotating_flux_torque_consistency=fine['mean_torque_flux_relative_difference']<=.05,
        assumed200V_bus_operating_point=fine['assumed_200V_bus_voltage_feasible'])
    allmon=next(s for s in mon['summaries'] if s['cohort']=='all');chosen=thermal['selected_minimum_copper_within_tested_candidates']
    status=dict(status='OPTIMIZATION_EXPERIMENTS_COMPLETE_WITH_EXPLICIT_OPEN_GATES',date_jst='2026-11-09',all_annotated_defects_closed=False,
        stress_5percent_pass=False,original_G1_primary80_pass_preserved=True,original_stress_heavy_reduction_percent=2.93810213086165,
        new_actuator_controller_adopted=False,development_trajectories=72,unique_development_tasks=6,
        standalone_C_first_period_inclusive_timing_pass=native['status'].endswith('_PASS'),standalone_C_p99_ms=native['p99_ms'],standalone_C_max_ms=native['maximum_ms'],
        original_MATLAB_full_first_period_1ms_pass=False,new_MATLAB_producer_exit_gate_pass=False,numerical_independent_readback_exit=0,
        predictor_independent_tasks=56,tight_monitor_misses=allmon['monitor_misses'],predeclared_conservative_expanded_forecast_misses=allmon['legacy_expanded_misses'],predictor_RMS_reduction_percent=allmon['RMS_reduction_percent'],
        conditional_EM_subgates=em_gates,all_listed_conditional_EM_subgates_pass=all(em_gates.values()),complete_physical_G2_pass=False,
        conditional_nominal_thermal_selected_candidate=chosen,field_loss_input_time_mesh_targets_met=thermal['field_time_mesh_loss_targets_met'],
        actual_thermal_rating_or_experimental_validation_complete=False,original_control_motor_parameters_replaced=False)
    (ROOT/'OPTIMIZATION_STATUS.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['## Material Passport','','- Origin Skill: academic-research-suite / experiment-agent','- Origin Mode: validate','- Origin Date: 2026-11-09','- Verification Status: VERIFIED for listed numerical checks; physical ratings and failed software exit gates remain open','- Version Label: B_remaining_optimization_v4','','## 本轮结论','',
        '已完成控制候选探索、计算后端导出、预测误差独立复核，以及条件性非线性电磁与热模型的数值验证。**没有把四项全部改标为通过。** 原G1主验证80配对任务的5.966%重载降峰证据保持冻结，原应力组2.938%仍未达到5%；本轮未采用破坏原任务门槛的新控制器。','',
        '| 原开放项 | 本轮结果 | 未关闭的边界 |','|---|---|---|',
        '| 应力组降峰不足5% | 12候选×6已观察任务，共72条开发轨迹；达到5%的候选违反跟踪或最小速度门槛，全部未进入新控制器主验收 | 原5%应力目标仍未达到；不宣称全局不可行 |',
        f"| 额外串行全栈1ms | 独立C后端30000次，含各实例首周期：p99={native['p99_ms']:.6f}ms，最大{native['maximum_ms']:.6f}ms | MATLAB初始化/新生产退出仍失败；非硬件WCET |",
        f"| 原7个未覆盖节点 | 新56任务：新紧包络{allmon['monitor_misses']}个未覆盖；预先冻结的保守扩展包络{allmon['legacy_expanded_misses']}个；预测RMS下降{allmon['RMS_reduction_percent']:.3f}% | 保守区间更宽；不构成机械硬约束证明 |",
        f"| 电磁与热额定 | 完成17点局部dq/差分矩阵，以及已核验真实80A激励的单工作点旋转场；所列电磁子门槛{'通过' if all(em_gates.values()) else '有未通过项'}；完成损耗链接热数值校核 | 真实材料/温度/冷却/工作制/实测温升未识别，物理G2/G3未通过 |",'',
        '## 任务与数据身份','',
        '控制开发72条轨迹只来自6个已经观察的任务，不能写成72个独立验证样本。新监测器校准使用原K24、已观察V80及S16的120条选中策略轨迹；旧V80对于新监测器是校准资料。原执行控制器没有变化，因此原控制性能证据保持其历史身份。',
        '新监测器独立审计为40个W随机任务和16个T应力任务，种子基数3384300/3384400，合计56个新任务。因软件入口修复重跑同一56任务不增加独立样本量。两轮生产的14组物理数组及监测预测逐位相同；独立只读会话完成840项数组检查且退出0，Python完成896项原始指标及126360项预测数值检查。两个生产进程的堆损坏退出均保持失败，数值复核不能替代生产入口整体验收。','',
        '## 控制性能探索','',
        '测试有界指令冲量余量、较早的测量支撑激活、名义模态延时调整三类候选。各类都保持原假设M_f、原始参考、局部参考能力、电压、电流PI与14状态动力学。只用当前/过去测量和收到的报告；未把真实支路转矩、真实参数或未来事件送入控制。',
        '试点S001/S005/S009/S013是四族已观察代表，不等于原正式应力重载子集S003/S007/S011/S015。达到5%试点收益的候选在原始RMSE或最小叶片速度上越界；未把试点均值当正式应力验收，也未对旧V80改标签以选择控制器。具体全部失败与独立物理复算见reports/development_families_independent_audit.json。','',
        '## C运行后端与MATLAB边界','',
        f"C后端复用冻结的控制器、电流PI和新监测器方程，固定内存阵列接口替代MATLAB动态数组分配。10000次外环和100000次电流环回放与保存值比较：最大电流参考差{native['equivalence']['maximum_iq_difference_A']:.3g}A，预测差{native['equivalence']['maximum_monitor_prediction_difference_Nm']:.3g}N·m，物理施加电压差{native['equivalence']['maximum_physical_voltage_difference_V']:.3g}V。",'',
        '计时包含原始帧/参考构建、控制决策、数值诊断、新预测和十次按时间顺序的本地PI及物理电压限幅；文件读取、固定传播矩阵和测试用比较/校验在计时外。noinline、编译屏障及volatile数值消费防止计算被删去。3组固定试验全部保留首周期与离群值，未改变优先级/亲和性。','',
        '这是Windows单线程回放原型，不是已完成ADC/PWM硬件联调、并发/中断或硬件WCET验收。MATLAB暖态含新预测的30000次试验p99=0.1313ms、最大0.4572ms，但初始化出现1.526ms；固定尺寸MATLAB初始化尝试反而最大2.7462ms，未采用。两次新生产仍有0xC0000374退出；原G0声明范围不因此扩大。自包含运行包见独立C控制核心ZIP。','',
        '## 新预测器与包络','',
        '利用原动量估计的低频分量和名义弹性估计的高频分量修正预测初值。权重只在观察校准资料中按固定规则选择；传播模型、权重和各上下文/节点包络均在新56任务之前冻结。控制分配动作完全不变，6000更新比较中电流参考差0，复现用例14组物理数组逐位一致。经典互补滤波本身不是新发明。','',
        '| 同一批新任务 | 任务数 | 原K24包络未覆盖 | 扩展120校准原预测器包络未覆盖 | 新预测器紧包络未覆盖 | 新预测器RMS下降 |','|---|---:|---:|---:|---:|---:|']
    for s in mon['summaries']:
        lines.append(f"| {s['cohort']} | {s['tasks']} | {s['legacy_K24_misses']} | {s['legacy_expanded_misses']} | {s['monitor_misses']} | {s['RMS_reduction_percent']:.3f}% |")
    lines+=['','扩展保守包络与新紧包络是预先冻结的不同方案，不能把保守方案的零未覆盖转嫁给新紧包络。原7节点是历史V80结果，新56任务的分母不同；应比较表中的同批结果。14040个节点行不是独立样本。初始一致性特征不可用的56个窗口按未知记录，未填零。所有未覆盖、域外与未知均保留。','',
        '80kN·m仍是研究评价界，执行分配记录checked_not_enforced。保持输入的五个离散节点经验覆盖不等于连续时间、实际闭环或机械硬约束证明。','',
        '## 非线性电磁数据','',
        '条件性36槽6极、180mm叠长、每线圈3匝、星接、单并联支路；不是师兄原机的实物复刻。钢材使用本机安装库39点DW465_50曲线，真实批次与曲线温度未验证；PM的Br/磁导率/导电率也是明确假设。',
        '17点包含9点id/iq网格及id0/iq80A附近±1/±2A差分。局部增量矩阵必须保留交叉项，见em/conditional_grouped_dq_export.json；不能自动填入原双常数Ld/Lq模型。','',
        f"差分步长变化{100*dq['finite_difference_step_relative_change']:.6f}%，交叉互易残差{100*dq['cross_reciprocity_relative_residual']:.6f}%，矩阵正定。空载旋转反电势基波推得磁链{no['derived_PM_flux_Wb']:.9f}Wb；这是条件性模型一致性检查，不是实际反电势测量。",'',
        '| 真80A旋转点 | 平均转矩N·m | 铁耗W | PM涡流W | 有功段铜耗W | dq磁链转矩差 |','|---|---:|---:|---:|---:|---:|']
    for p in field['points'][1:]:lines.append(f"| {p['name']} | {p['last_cycle_average_torque_Nm']:.6f} | {p['CoreLoss_last_cycle_W']:.6f} | {p['SolidLoss_last_cycle_W']:.6f} | {p['StrandedLoss_last_cycle_W']:.6f} | {100*p['mean_torque_flux_relative_difference']:.6f}% |")
    lines+=['',f"时间步长平均转矩变化{100*field['time_torque_relative_change']:.6f}%，空间网格变化{100*field['mesh_torque_relative_change']:.6f}%；各损耗收敛及逐项门槛见OPTIMIZATION_STATUS.json。电流为相峰值80A（平衡正弦相RMS约56.5685A），电源200V、转速200rpm均为本条件算例。",'',
        '磁静态转瞬态时绕组激励曾被重置为0mA，这是本轮转换脚本漏掉绑定检查造成的实质缺陷。旧B4_Q80标签的零电流结果已排除，不作负载或热依据。修复后每次求解前重绑三相Current并回读，求解后按全部时间点核对实际电流；外部串联R/L设0，实际有功段电阻由导电率与几何体现，端部电阻另计。此缺陷及所有失败/取消/超时记录均保留。','',
        '稳态按预先固定的周期重复性规则确认；先取2电周期，必要时扩展到3周期。未把超时当收敛。原完整3周期的超时和无效激励记录不被后续成功替换。仿真保存可回读标量曲线与网格/日志；SaveFieldsNone时不声称任意时刻B/H场快照均已归档。','',
        '## 场损耗链接的条件性热设计','',
        '四节点网络包括绕组、定子、转子/磁体和机壳。接入实际条件性FE铁耗/PM损耗与几何完整相电阻，包含端部铜耗和Rs(T)；热容由几何质量与具名比热假设构建。精确周期固定点、独立图形式Radau方程、步长与能量检查分别核对。',
        '环境40℃、节点120℃限值、机壳对环境12W/K及内部热导均是具名假设。间歇工作制为恒定200rpm数值台架下10s通80A/50s断电流，不是已识别的风机实际工作制。磁体Br(T)、铁损温度修正、实测冷却和温限均缺，不能宣称真实热额定。','',
        '| 线圈区域铜占比 | 毛槽铜占比 | 铜质量kg | 相R20Ω | 连续80A最高℃ | 120℃假设余量℃ | 周期最高℃ |','|---:|---:|---:|---:|---:|---:|---:|']
    for d in margin['designs']:lines.append(f"| {d['coil_region_fraction']:.2f} | {d['gross_slot_fraction']:.4f} | {d['copper_mass_kg']:.6f} | {d['phase_R20_ohm']:.9f} | {d['nominal_continuous80_max_C']:.4f} | {d['nominal_margin_to_assumed120_C']:.4f} | {d['periodic_max_C']:.4f} |")
    lines+=['','提高铜占比保持外形与转子惯量，但增加铜质量；未把材料成本隐藏为免费收益。名义最少铜可行候选与考虑非铜耗±20%后的余量候选分别报告。若冷却降为0.5倍，本轮候选仍可能不满足80A连续条件；已有27个冷却/损耗场景全部保留。电压需求以FE感应电压加完整热态相电阻重构，和115.47V研究母线矢量界比较。',
        '电流包络只到已映射80A；达到80A上界的设计记作“至少80A、右删失”，不虚构更高连续额定。电磁/热设计参数未回填G1原始比较机，也未运行公平四组合G4。','',
        '## 仍需完成的工作','',
        '- 原同资源应力降峰5%目标；保持任务与速度门槛，不以削弱任务或放大资源换通过。',
        '- 新MATLAB生产入口的堆损坏退出；已验证的独立C核心是另一运行后端。',
        '- 新紧预测包络的3个应力未覆盖节点及更严格的有效域/不确定性论证；保守区间零覆盖遗漏仅限已测有限节点。',
        '- 真实材料磁/热/退磁曲线、实际冷却/工作制/温限与留出温升实验，以及更广工况电磁参数图。',
        '- 新旧电机×新旧控制的四组合公平比较；不从本轮单机条件性设计外推出三电机结构数量优势。','',
        '## 文件入口','',
        'OPTIMIZATION_STATUS.json为结构化状态；runtime ZIP为自包含C原型；reports为全部审计/失败/包络/计时；em为场数据与映射；thermal/fill_optimization_field为最终条件性热结果。完整原始MAT位于results，其目录链接到E:已明示工作区。源码、配置、项目/结果与SHA-256索引一并交付。原G1v3/G0证据保留。','',
        '接口依据：[PyAEDT旋转电机例程](https://examples.aedt.docs.pyansys.com/version/dev/examples/low_frequency/motor/aedt_motor/pm_synchronous.html)、[Maxwell旋转运动接口](https://aedt.docs.pyansys.com/version/stable/API/_autosummary/ansys.aedt.core.maxwell.Maxwell2d.assign_rotate_motion.html)。阈值为项目预声明研究目标，不是行业许用值。']
    (ROOT/'reports/方案B剩余边界优化与条件性验收报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (ROOT/'00_优化结果从这里开始.md').write_text('# 本轮结果\n\n先读reports/方案B剩余边界优化与条件性验收报告.md和OPTIMIZATION_STATUS.json。四项没有全部关闭；旧G1主验证不被覆盖。\n\n独立C核心自包含ZIP可直接回放，计算后端与MATLAB/实机验证分开。原始数据在results链接的E:工作区。\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in status.items() if k not in ['conditional_nominal_thermal_selected_candidate','conditional_EM_subgates']},indent=2))
if __name__=='__main__':run()
