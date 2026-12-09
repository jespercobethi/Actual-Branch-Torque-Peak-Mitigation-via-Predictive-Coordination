from pathlib import Path
import json,hashlib,datetime,csv,math
root=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((root/rel).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    target=root/'OPTIMIZATION_STATUS.json';assert not target.exists()
    c=read('reports/C仿真生产后端_最终数值验收.json');field=read('em/verified_joint_refinement_receipt.json');native=read('em/native_fine_project_readback_v2.json');thermal=read('thermal/fill_optimization_field_joint_refined/thermal_optimization_receipt.json');margin=read('thermal/fill_optimization_field_joint_refined/thermal_margin_summary.json');monitor=read('reports/outer_interval_msvc_independent40_audit.json');timing=read('evidence/msvc_strict_stack_timing.json');v5=read('reports/predictive_velocity_v5_development_audit.json');old=read('reports/original_frozen_evidence_preservation.json')
    for path in ['evidence/finalize_verified_csim_process.json','evidence/joined_field_independent_audit_process.json','evidence/joint_refined_thermal_process.json','evidence/native_fine_project_readback_v2_process.json','evidence/msvc_strict_stack_timing_process.json','evidence/predictive_v5_independent_audit_process.json']:assert read(path)['actual_exit_code']==0,path
    assert field['all_listed_conditional_EM_subgates_pass'] and native['project_file_unchanged'] and thermal['field_time_mesh_loss_targets_met']
    assert not v5['eligible_candidates'] and c['all96_C_process_exit_codes_zero']
    summary=next(s for s in monitor['summaries'] if s['cohort']=='all');now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat()
    status=dict(status='FINITE_OPTIMIZATION_AND_INDEPENDENT_NUMERICAL_DELIVERY_WITH_OPEN_RESEARCH_GATES',updated_jst=now,all_annotated_defects_closed=False,
        original_G1_primary80_heavy_reduction_percent=5.966036506689432,original_stress_heavy_reduction_percent=2.93810213086165,stress5percent_target_met=False,new_controller_adopted=False,
        changed_controller_development_trajectories=126,zero_gain_regression_trajectories=3,unique_observed_development_tasks=6,candidate_policies=21,new_independent_control_validation_performed=False,
        independent_C_closed_loop_production_96_pass=True,C_recomputed_14state_plant=True,Matlab_native_heap_defect_resolved=False,long_MSVC96_exit=read('evidence/msvc_combined_process.json')['actual_exit_code'],bounded4_route_pass=False,bounded4_first_failed_chunk=10,
        C_verified_timing=c['protected_timing'],MATLAB_strict_codewarm_30000_p99_ms=timing['p99_ms'],MATLAB_strict_codewarm_30000_max_ms=timing['maximum_ms'],MATLAB_strict_codewarm_pass=timing['all_three_trials_pass'],MATLAB_cold_code_initialization_max_ms=timing['all40000_including_first_cold_code_warmup_max_ms'],hardware_WCET_certified=False,
        independent_outer_interval_tasks=40,interval_outer_misses=summary['outer_misses'],interval_domain_range_exits=monitor['confirmed_feature_range_exit_windows'],unavailable_initial_consistency_windows=monitor['unavailable_feature_windows'],point_forecast_RMS_reduction_percent=summary['point_RMS_reduction_percent'],outer_width_increase_over_expanded_legacy_percent=summary['outer_width_increase_over_legacy_percent'],
        conditional_EM_subgates=field['conditional_EM_subgates'],conditional_EM_listed_numerics_pass=True,native_Maxwell2D_model_reopen_pass=True,real_motor_rating_G2_complete=False,
        conditional_thermal_numerics_pass=True,conditional_nominal_minimum_copper_fill=.5,conditional_margin_candidate_fill=.6,material_temperature_or_cooling_duty_identified=False,real_thermal_rating_G3_complete=False,
        original_control_motor_parameters_replaced=False,fair_new_old_motor_controller_G4_complete=False,original_G1_inventory_hashes_preserved=old['original_G1_inventory_files'])
    target.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
    lines=['# 方案B剩余边界优化与独立数值核验','',f'更新：{now}。本轮按原假设 M_f、原任务与资源边界工作。**应力组5%目标仍未达到；真实电机/热额定仍未验收。**','',
    '## Material Passport','','- Origin Skill: academic-research-suite / experiment-agent','- Origin Mode: validate','- Verification Status: 逐项数值检查通过；未关闭项按下文保留','- Version Label: B_remaining_optimization_v4_and_separate_v5_development','',
    '## 四项结果','',
    '| 项目 | 本轮实测/计算结果 | 当前边界 |','|---|---|---|',
    '| 应力降峰不足5% | 21个候选在6个已观察任务上完成126条开发轨迹，另3条零增益回归。未采用新控制器 | 原主验证80配对重载降峰5.966%保持冻结；原应力重载2.938%仍未达到5% |',
    f"| 串行全栈1ms | 预热后MATLAB严格3×10000样本：p99={timing['p99_ms']:.4f}ms，最大{timing['maximum_ms']:.4f}ms；独立C全数值周期576000样本最大{c['protected_timing']['maximum_ms']:.6f}ms | MATLAB冷启动{timing['all40000_including_first_cold_code_warmup_max_ms']:.4f}ms；Windows测试不构成硬件WCET |",
    f"| 经验包络未覆盖 | 新40任务2050个保持输入窗口、10250个节点行，外包络未覆盖{summary['outer_misses']}，点预测RMS下降{summary['point_RMS_reduction_percent']:.3f}% | 原56紧包络3次遗漏保留；区间全宽较预冻结旧保守包络增加{summary['outer_width_increase_over_legacy_percent']:.3f}%；有限节点覆盖不是连续安全证明 |",
    '| 电磁/热额定 | 实际Maxwell二维条件模型、17点dq局部映射、真实80A旋转场及同时间步长网格对照通过列明数值门槛；场损耗链接热模型通过独立数值校核 | 材料温度/退磁曲线、冷却、工作制、温限与温升实测仍缺，物理G2/G3未关闭 |','',
    '## 控制性能：负结果与选择规则','',
    '执行策略保持原 blade_handoff。所有候选保持原电流/电压、局部参考限幅、电流PI、14状态动力学及原始外部参考。在线只使用现有测量、历史和收到的容量报告；真实支路转矩、真实参数、未来负载/容量日程及离线对照轨迹均未进入控制器。','',
    'V4开发包括指令冲量余量、提前激活、名义模态延时、互补初值分配及反向速度保护。19候选×6任务=114轨迹，两个零增益回归；先前有限筛查结论完整保留。达到代表应力均值5%的候选违反跟踪或反向速度门槛。反向保护0.5增益仅降峰4.757%，反向速度仍恶化0.114deg/s；提高至2后速度改善而降峰3.084%。','',
    '用户继续后单独启动V5结构开发：用固定名义11状态模型预测30ms后的叶片速度，以已有互补支路估计和快速负载估计构造初值，沿容量比例方向计算补偿，再受原指令冲量、容量和斜率界限制。两个预先固定增益0.5/1完成12轨迹和1个零增益回归，进程自然退出0。20594个独立名义速度重构检查最大差7.91e-16rad/s，192项原始指标复算一致。','',
    'V5改善跟踪/反向速度，但代表应力平均峰值反而增加，V039最坏峰值增幅8.158%，超过原1%伤害界；两候选均拒绝，未进入剩余开发、校准或新独立主验证。没有以跟踪改善替代峰值门槛。','',
    'S001/S005/S009/S013是已观察的四组代表，不等于正式应力重载子集S003/S007/S011/S015。126条开发轨迹只涉及6个已观察任务，不能写成126个独立样本。有限候选失败不构成全局控制不可行性定理。经典ZV输入整形、互补滤波、区间外包络及预测保护操作本身不作为新发明。','',
    '## 软件与证据：有效路线和仍失败的路线','',
    'MATLAB R2021b原生退出仍可重现堆损坏0xC0000374。去除CLR哈希、补齐MEX API版本声明、MSVC接口重建及4任务短批均保留完整尝试。4任务路线前9批通过，第10批W037–W040完成数值工作及模块卸载后退出失败，因此整体未通过；没有拼接成功批次掩盖失败。纯MATLAB大批兼容结构序列化也在第70个任务后失败。','',
    '已完成独立C闭环生产后端。MATLAB只生成冻结名义模型、初始状态、原RandStream噪声及外生输入；C逐步重算14状态、1ms控制、100μs电流PI、局部容量参考限制、物理电压投影、抗饱和和原RK4子步。控制核源码不变，未来真实状态/转矩/电流指令未写入输入格式；真实参数和未来外生输入只在离线仿真器侧，控制核仅接收当前测量、当前参考及当前收到的容量。','',
    f"96个C进程全部退出0，576000次外环和5760000次电流更新完成；{c['holding_window_torque_scalar_checks']}个保持窗口转矩元素对照通过。状态、转矩、电压、电流指令、点预测/修正及区间主要信号与冻结MATLAB结果一致，能量/功率最大差分别3.41e-13J/4.55e-13W。两次独立MATLAB只读会话均退出0，完成{c['readback_physical_identity_checks']}项物理恒等关系检查。畸形输入按预期退出82且不创建输出。",'',
    '这是一条独立C数值生产＋现有MATLAB输入/读取验证的已验证路线。MATLAB原生堆损坏首次破坏点尚未定位，原生长批/4任务短批保持失败；原G0已通过证据的声明范围不扩大。新后端重算相同96任务增加0个统计单位，没有重新调参或重跑N=200。','',
    '## 计算时序','',
    f"严格MATLAB试验包含当前帧/参考/收到报告构建、原控制器、新点预测、外包络、由新算出的电流指令作局部真实容量限幅、十次顺序PI、物理母线投影与积分回算。完整10000周期代码预热后，三组10000周期p99={timing['p99_ms']:.4f}ms，最大{timing['maximum_ms']:.4f}ms，三个试验均通过0.8/1ms界。每个新实例首周期均保留；原始40000行包含整轮代码预热。",'',
    f"冷代码/模块初始化最大{timing['all40000_including_first_cold_code_warmup_max_ms']:.4f}ms，不能据此宣称冷启动全程1ms。没有按耗时删去任何样本，没有调整进程优先级/亲和性。",'',
    f"独立C保护计时包含控制、互补预测与外包络、十次PI/物理限幅及14状态RK4、采样与数值记录。全部数值产品在末时间戳前进入volatile校验和并加编译器屏障，校验开销计入。576000样本（含96实例首周期、无代码预热剔除）p99={c['protected_timing']['p99_ms']:.6f}ms、最大{c['protected_timing']['maximum_ms']:.6f}ms。参考当前值预载，轨迹生成、配置、文件读写和缓冲分配在周期外；Windows实测不等于ADC/PWM/中断/硬件WCET验收。",'',
    '## 预测器与新40任务','',
    '点预测初始化使用动量估计的低频成分与名义弹性估计的高频成分，权重η=1在已观察120条轨迹上按冻结规则选择。该监测器不改变执行动作。原K24、V80与S16对于新监测器是校准数据，旧V80不能重复作为新监测器独立验证。','',
    '初始新56任务（W40/T16）中点预测RMS下降38.992%，新紧区间仍有3个应力节点遗漏；同批历史K24旧区间33个遗漏，预先冻结的扩展120旧区间0个遗漏。这些数据完整保留，不能把保守旧区间的零遗漏转嫁给紧区间。原历史7个遗漏来自不同批次，不能直接作7→0配对结论。','',
    '随后冻结两个既有区间的外包络：下界为两个下界的较小值，上界为两个上界的较大值。这个初等集合包含关系不使用真实残差。另取R24/Q16共40个新任务（种子基数3385800/3385900）作独立检验；旧56在制定外包络时已经观察，未计入新规则独立验收。','',
    '| 新40同批比较 | 扩展旧预测 | 新点预测紧区间 | 外包络 |','|---|---:|---:|---:|',
    f"| 未覆盖节点行 | {summary['legacy_expanded_misses']} | {summary['complementary_tight_misses']} | {summary['outer_misses']} |",
    f"| 点预测RMS/N·m | {summary['legacy_RMS_Nm']:.6f} | {summary['complementary_RMS_Nm']:.6f} | 点值采用新预测 |",
    f"| 平均区间全宽/N·m | {summary['legacy_mean_full_width_Nm']:.6f} | {summary['complementary_mean_full_width_Nm']:.6f} | {summary['outer_mean_full_width_Nm']:.6f} |",'',
    f"新点预测RMS下降{summary['point_RMS_reduction_percent']:.3f}%，外包络较扩展旧区间平均全宽增加{summary['outer_width_increase_over_legacy_percent']:.3f}%。2050窗口、10250节点行，40任务完成/尾部稳定均40/40、物理失败0；720万因果预测标量、720万端点检查通过。确认特征域外0，初始一致性不可用40窗口按未知记录。",'',
    '新40中三种区间恰好均为零遗漏，不据此宣称外包络覆盖率统计优于旧区间。旧56紧区间3次遗漏没有被抹掉。节点行存在相关性，独立单位是任务。保持输入五个离散节点的经验覆盖不等于连续时间、实际闭环未来全部动作或机械硬约束证明；80kN·m仍是评价界，执行器约束标记保持checked_not_enforced。','',
    '## 实际ANSYS条件模型与电磁数值验收','',
    '已建立并实际求解的Maxwell2D模型：36槽、6极、180mm叠长、每线圈3匝、两层72个线圈边、12个V形磁体、星接单并联支路。不是师兄原机的实物复刻。钢材为安装库DW465_50的39点B–H数据；磁体Br/磁导率/电导率及材料温度行为未实测。局部17点dq映射矩阵保留交叉项，禁止直接把它化为旧Mf两常数Ld/Lq并自动替换。','',
    '| 已完成真实80A点 | dt/ms | 平均转矩/N·m | 铁耗/W | PM涡流/W | 有功段铜耗/W |','|---|---:|---:|---:|---:|---:|']
    for p in field['points'][1:]:lines.append(f"| {p['name']} | {p['dt']*1000:.3f} | {p['last_cycle_average_torque_Nm']:.6f} | {p['CoreLoss_last_cycle_W']:.6f} | {p['SolidLoss_last_cycle_W']:.6f} | {p['StrandedLoss_last_cycle_W']:.6f} |")
    lines += ['',f"时间步长平均转矩变化{100*field['time_torque_relative_change']:.6f}%，空间网格变化{100*field['mesh_torque_relative_change']:.6f}%；PM涡流时间变化{100*field['loss_relative_changes']['SolidLoss_last_cycle_W']['time']:.6f}%、空间变化{100*field['loss_relative_changes']['SolidLoss_last_cycle_W']['mesh']:.6f}%，全部列明子门槛通过。",'',
    '原1ms→0.5ms PM变化11.956%及0.5→0.25ms变化约7.07%保持为未通过。没有放宽损耗5%界，也没有采用失败的短1.5周期窗口、RK回退或四核非等价结果。两条完整时间步长证据保存后，重复精网格副本由官方接口正常停止，v7整进程退出1保持部分/取消状态；最终匹配空间点来自完整退出0的v8，未把被取消点改标为通过。','',
    '重新打开最终工程后89对象、72线圈边、12磁体坐标系、三相Current表达式及1601点转矩/损耗/电流/磁链/感应电压曲线回读一致，工程SHA-256未变化。电流型绕组保存的Resistance显示默认1Ω，该字段对Current类型不启用；此前请求0Ω不能当保存值。总相电阻由几何和端部另行计算，并以场中有功段铜耗校核，详见“电流激励非生效电阻字段说明.md”。[Maxwell2024R2绕组字段](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/AssigningaWindingSetupforaTransientSolver.htm)。','',
    '早期B4_Q80标签实际电流为0，是转换脚本遗漏三相重新绑定造成的实质缺陷，相关负载/热输入已排除。修复后每一点均逐时间核验实际80A与几何电阻，未用错误零电流点作负载依据。SaveFieldsNone保留可回读标量/网格/项目，不声称任意B/H场快照已保存。','',
    '## 条件热设计、代价与额定边界','',
    '四节点热网络由几何质量/具名比热、独立场中定子/转子铁耗与磁体涡流、有功段及端部完整相电阻构建，含Rs(T)反馈和热态电压重构。精确周期固定点、能量平衡、1s/0.5s步长及独立图形式Radau方程核对通过。','',
    '环境40℃、节点120℃界、机壳对环境12W/K和内部热导均为假设。工作制为恒200rpm台架下10s通80A、50s断电流，不是已识别的实际风机工作制。80A为相峰值，正弦相RMS约56.5685A。','',
    '| 线圈区铜占比 | 毛槽铜占比 | 铜质量/kg | 相R20/Ω | 连续80A最高/℃ | 相对假设120℃余量/℃ | 周期最高/℃ |','|---:|---:|---:|---:|---:|---:|---:|']
    for d in margin['designs']:lines.append(f"| {d['coil_region_fraction']:.2f} | {d['gross_slot_fraction']:.4f} | {d['copper_mass_kg']:.6f} | {d['phase_R20_ohm']:.9f} | {d['nominal_continuous80_max_C']:.6f} | {d['nominal_margin_to_assumed120_C']:.6f} | {d['periodic_max_C']:.6f} |")
    lines += ['',
    '在三个已测候选中0.5为名义最少铜可行点，但余量仅0.804℃，非铜耗增加20%时120.510℃而失败。0.6的连续最高104.258℃、+20%非铜耗105.517℃，代价为相对0.4增加50%铜质量；冷却降至0.5倍时最坏152.553℃仍失败。未把铜质量增加记作同资源控制收益。','',
    '电流能力只映射至80A，达到上界记为“至少80A、右删失”，不推称更高额定。Br(T)、退磁、材料损耗温度曲线、实测冷却/工作制/温限及温升留出验证缺失；热态输出转矩也未独立验收。这是场损耗链接LPTN数值验证，不是Icepak/实物热额定试验。原控制机参数不回填，旧/新电机×旧/新控制公平四组合G4未完成。','',
    '## 可复查入口','',
    '- OPTIMIZATION_STATUS.json：逐项机器可读状态。','- reports/C仿真生产后端_最终数值验收.json：96次C正常退出、两次MATLAB只读核验、保护计时。','- results/csim_numeric_v2：正式紧凑MAT数值数据；src/load_csim_signals.m逐例读取，验证后的计时由独立补充表提供。','- E:/B_remaining_optimization_20261109_v4/csim：冻结输入、原始二进制和可执行后端；存储索引/复现包另列。','- em/verified_joint_refinement_receipt.json与native_fine_project_readback_v2.json：匹配网格/时间与原生工程回读。','- thermal/fill_optimization_field_joint_refined：最终场损耗快照、27场景、温度/电流/热态电压与独立检查。','- reports/predictive_velocity_v5_development_audit.json：V5负结果及20594次名义速度核对；其余V4负结果分别保留。','',
    '全部原始轨迹、源代码、配置、日志、退出码、失败与取消说明和SHA-256索引保留。大体量数据位于明确记录的E盘工作区，D盘results目录为NTFS目录链接。原G1/G0冻结证据保持不变。','']
    (root/'reports/方案B剩余边界优化与独立核验报告_20261110.md').write_text('\n'.join(lines),encoding='utf-8')
    (root/'00_优化结果从这里开始.md').write_text('# 本轮交付入口\n\n先读 reports/方案B剩余边界优化与独立核验报告_20261110.md 和 OPTIMIZATION_STATUS.json。\n\n应力组5%仍未达；已有独立C完整仿真可靠路线、严格预热时序通过、新40区间审计及条件性电磁/热数值验证。MATLAB原生退出和真实额定验证保持开放。\n\n原G0/G1冻结证据完整保留，大数据实际存于已明示E盘工作区。\n',encoding='utf-8')
    print(json.dumps(status,ensure_ascii=True,indent=2))
if __name__=='__main__':main()
