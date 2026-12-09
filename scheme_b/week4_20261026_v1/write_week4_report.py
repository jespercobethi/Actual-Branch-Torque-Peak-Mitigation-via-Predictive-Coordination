from pathlib import Path
import json,csv,math
root=Path(__file__).resolve().parent
s=json.loads((root/'results/week4_summary.json').read_text('utf-8'))
def read(name):
    rr=list(csv.DictReader((root/'results'/name).open(encoding='utf-8-sig')))
    for r in rr:
        for k,v in list(r.items()):
            try:r[k]=float(v)
            except ValueError:pass
    return rr
def table(headers,rows):
    def display(x):return ('是' if x else '否') if isinstance(x,bool) else str(x)
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(display,r))+'|' for r in rows])
names={'window_cost':'窗口基线','govern_full':'原完整治理','guard_static':'任务准入+旧裕度','guard_global':'任务准入+新全局裕度',
       'guard_context_nomonitor':'任务准入+上下文裕度','guard_context':'上下文裕度+一致性监测'}
groups={g['variant']:g for g in s['groups'] if g['split']=='validation'}
summary_table=table(['策略','平均实际峰值 kN·m','原始参考RMSE °','实际介入更新数','旧阈值失败/16','末端完成/16'],[
    [names[v],f"{groups[v]['mean_tau_peak_Nm']/1000:.6f}",f"{groups[v]['mean_angle_rmse_deg']:.6f}",int(groups[v]['sum_admitted_updates']),
     int(groups[v]['sum_legacy_software_failure']),int(groups[v]['sum_tail_settled_observed'])] for v in names])
rows=read('all_metrics.csv');obs=[r for r in rows if r['split']=='observed'];event=read('events/mechanism_summary.csv')
mechanism=[]
for cid in ('R003','R047','W003','W007'):
    e={r['variant']:r for r in event if r['case_id']==cid};b=e['window_cost']['positive_deficit_impulse_after_heavy_Nms']
    for v in ('window_cost','govern_full','authority_base','reference_replay','request_replay','shadow'):
        r=next(x for x in obs if x['case_id']==cid and x['variant']==v)
        mechanism.append([cid,v,f"{r['tau_peak_Nm']/1000:.4f}",f"{r['angle_rmse_deg']:.5f}",
                          f"{e[v]['positive_deficit_impulse_after_heavy_Nms']/1000:.4f}",f"{e[v]['positive_deficit_impulse_after_heavy_Nms']/b:.3f}"])
mechanism=table(['样本','消融','峰值 kN·m','原始RMSE °','重载后正缺额积分 kN·m·s','相对窗口倍数'],mechanism)
decisions=table(['策略','重载类平均降峰率','≤1%峰值恶化','≤5%原始RMSE恶化','无新增失败/删失','通过综合门槛'],[
    [d['variant'],f"{d['heavy_mean_peak_reduction_percent']:.6f}%",d['no_peak_harm_over_1percent'],d['no_raw_rmse_harm_over_5percent'],
     d['no_new_legacy_failure'] and d['no_new_completion_censoring'],d['pass_pilot_gate']] for d in s['pilot_decisions']])
coverage=table(['策略','选窗×节点行数','新全局包络外行数','上下文包络外行数','全局完全覆盖轨迹/16','上下文完全覆盖轨迹/16'],[
    [r['variant'],r['node_window_rows'],r['global_uncovered'],r['context_uncovered'],r['global_covered_trajectories'],r['context_covered_trajectories']]
    for r in s['window_coverage']])
checks=read('validation_trajectory_checks.csv');guardchecks=[r for r in checks if r['variant'].startswith('guard')]
cmdmax=max(r['max_command_difference_vs_window_Nm'] for r in guardchecks)
taumax=max(r['max_torque_difference_vs_window_Nm'] for r in guardchecks)
proposal=sum(r['candidate_change_updates'] for r in guardchecks)
veto=sum(r['monitor_only_potential_veto_updates'] for r in guardchecks)
gateactions=sum(r['admitted_updates'] for r in guardchecks)
anypass=any(d['pass_pilot_gate'] for d in s['pilot_decisions'])
text=f'''# 第四周结果：治理退化机制、准入修正与新的留出验证

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Origin Date: 2026-10-26
- Verification Status: VERIFIED仅指本文件列明的软件复跑/残差；性能结果为有限仿真描述
- Version Label: B_week4_v1

本周完成**176条6 s新仿真**、24条机制时间轴、8条新校准和96条新验证策略的保持输入窗口审计。任务级失败{len(s['task_failures'])}项；执行数值回退{s['total_numeric_failures']:.0f}次，候选求解失败{s['total_candidate_numeric_failures']:.0f}次。失败的控制性能完整保留，未更改阈值或验证样本。

核心结论：解除新增总量削减对参考authority的反馈，不能消除已有重载退化；保持转矩供给被削减、共同速度下降以及柔性力矩/估计误差增大构成需要同时考虑的闭环链条。新的准入修正必须与“未介入”等价基线分开解释。本批候选{'有策略通过' if anypass else '全部未通过'}综合继续门槛。

## 1. 新验证：16条配对样本，4类各4条

{summary_table}

每个策略都运行同样的16个对象/事件/噪声组合。峰值均值是每条轨迹先取完整0.1 ms实际峰值后再平均。共96000次协调更新/策略，更新数不是独立实验重复。旧阈值是原软件协议中的电流/速度/跟踪等判据，与80 kN·m研究界分开。

全部4种guard策略共{gateactions:.0f}次实际总量介入；其候选曾提出{proposal:.0f}次大于0.02 N·m的总量变化。相对window_cost，guard的最大指令差{cmdmax:.6g} N·m、最大实际转矩轨迹差{taumax:.6g} N·m。两项差都小于10⁻⁶ N·m，本研究尺度上相当于返回原基线，不能称为主动降峰。一致性监测在任务准入未拒绝、且候选确有改变量时的额外潜在否决计数为{veto:.0f}；其他监测报警可能与任务拒绝重叠或没有需要改变的指令。

## 2. 预先声明的综合继续门槛

重载类为F003/F007/F011/F015，不根据结果重新挑选。要求平均实际降峰≥5%、所有配对样本峰值恶化≤1%、原始RMSE恶化≤5%、无新增旧阈值失败/末端未完成，且两层求解无数值故障。

{decisions}

不以“比已经退化的完整治理好”作为创新效果的主比较。真正需超越的是原窗口基线。没有通过该门槛时，本周停止在同一验证集上的阈值搜索。

## 3. 已观察重载的机制消融

{mechanism}

shadow在4个样本的完整状态/实际力矩回归均与窗口基线一致，说明新增候选计算和诊断日志本身不改变动力学。authority_base仅改短缺量反馈口径，但4个样本的供给正缺额积分仍明显高于窗口；reference_replay也未普遍恢复原任务。因而“只修参考反馈便可解决”不符合这组数据。request_replay把共同请求固定到基线后仍可能严重退化，它是非部署诊断，不能作为新控制器比较收益。

离线动量方程最大核对残差为{s['momentum_identity']['momentum_identity_max_error']:.3g} rad/s²。正缺额使共同动量速度减小这一点是本模型方程的直接结果；柔性支路的后续峰值、估计偏差和参考反馈是耦合过程，现有消融没有将所有反馈通道完全正交化。正缺额积分只积分减速方向，不等于净速度变化。

部分诊断轨迹出现大幅倒退，表明策略在该假设模型中失败；本模型未描述机械限位等实机保护，不把这些数值直接解释为设备实际损伤或实机角度预测。

## 4. 误差包络与监测

新校准共1900行窗口×节点数据，normal1545行、stress355行。由同一数据计算全局和上下文1.10倍最大绝对误差，完整值见config/context_calibration.json。可观测一致性残差阈值分别为802.162498、905.575053 N·m；它们比较两个估计量，不是真实力矩误差界。

{coverage}

每行覆盖判断要求三个支路均在对应包络内。表中的全局/上下文包络对每一种策略的状态分别审计，不能只拿基线覆盖迁移给原完整治理。若guard未介入且轨迹相同，包络比较只是相同状态上的离线覆盖差，不能证明条件化或监测改善了主动控制。

以上是有限样本覆盖计数，没有确定性界或概率覆盖保证。校准最大值/阈值没有依据验证结果再放大；相关时间窗不作为独立样本计算置信度。

## 5. 软件与证据核对

- 控制器快照检查{s['controller_checks']['passed']}/{s['controller_checks']['checks']}通过，含输入盒、凸组合、准入拒绝、名义共同速度预算及候选求解状态。
- {len(s['regressions'])}组完整轨迹回归包含8条第三周基线和4条shadow，均按严格残差阈值核对；具体差值见week4_summary.json。
- 新验证96条的基础输入最大残差{s['trajectory_checks']['max_input_residual_Nm']:.6g} N·m；候选数值失败{s['trajectory_checks']['candidate_numeric_failures']:.0f}。
- 原始MAT、逐任务CSV、回执、完整日志和冻结执行源保留。第三周文件哈希保持检查见最终交付验证文件。
- MATLAB既有Settings退出错误保留；完成判断来自回执/数据/检查，不宣称干净退出。桌面双进程耗时包含候选计算和诊断，不作硬实时结论。

## 6. 去向

本周不将“输出松弛+总量治理”作为已验证的降峰主线。准入修正若返回窗口基线，只说明保守拒绝避免了这批不利介入。后续更合适的研究问题是：在维持原始任务的条件下，先识别可用总转矩/未来支撑能力，再处理差模分配与预测误差；没有任务保持和误差范围证据时，不继续增加经验开关。

电机相关任务谱、条件性能力缺额和需要闭合的设计输入见04报告。原M_f数据并未变为M_ref/M_new；本周没有新电磁场设计或热额定结果。相关文献与本方法不能继承的理论条件见01报告。

图表：figures/fresh_validation_overview.png、observed_mechanism_traces.png、context_margin_coverage.png；同时提供FIG与PDF。原始结果在results下各阶段目录，所有配对差与决策门槛另有CSV。
'''
(root/'reports/03_第四周结果与机制结论.md').write_text(text,encoding='utf-8')
mot=read('motor_task_spectrum.csv');heavy={r['case_id']:r for r in mot if r['class']==3}
mt=table(['重载样本','名义q轴静态总能力 kN·m','相对180 kN·m名义缺额 kN·m'],[
    [cid,f"{r['nominal_total_q_only_capacity_during_heavy_Nm']/1000:.6f}",f"{r['nominal_q_only_load_capacity_gap_Nm']/1000:.6f}"] for cid,r in heavy.items()])
motor=f'''# 第四周电机任务谱与后续设计决策

日期：2026-10-26。数据源为16条新验证window_cost基线；每条3支路，共48条支路记录，不能当作48个独立试验。完整表见results/motor_task_spectrum.csv。

## 本周可以提供的任务接口

本批dq电流幅值峰值最大{max(r['dq_current_peak_A'] for r in mot):.6f} A，6 s等效相RMS最大{max(r['phase_RMS_equivalent_6s_A'] for r in mot):.6f} A；电机电磁转矩绝对峰值最大{max(r['motor_electromagnetic_torque_peak_Nm'] for r in mot):.6f} N·m，实际支路峰值最大{max(r['actual_branch_torque_peak_Nm'] for r in mot)/1000:.6f} kN·m，最大转速{max(r['motor_speed_peak_rpm'] for r in mot):.6f} rpm，最大电压利用率{100*max(r['voltage_utilization_max'] for r in mot):.4f}%。这些只是该假设对象和6 s任务的数值记录，不是连续额定值。

电机名义量仍为极对数3、R_s=0.0313903 Ω、L_d≈3.55146 mH、L_q≈3.72291 mH、ψ≈0.305133 Wb、J=0.06 kg·m²、N=600、U_dc=200 V、研究dq参考能力80 A。真实仿真参数继续按旧范围摄动。ψ的反电势线RMS解释、电流—铜耗与匝数口径等仍继承第一周未闭合标记。

等效相RMS按实际状态中的d/q轴电流计算：先对6 s内的(i_d²+i_q²)/2取时间平均，再开平方。它不是电流参考的RMS，也不是热额定。实际dq峰值略高于80 A参考界，反映电流环暂态；原模型不截断电气状态，不能据参考限幅声称实际电流全时刻严格限幅。

## 维持任务的能力问题

按控制器名义K_t、上报能力、id=0、零速静态的条件计算ΣN_iK_t,iI_i,reported，重载阶段得到：

{mt}

这是**名义q轴静态能力检查**。它没有考虑非零id的磁阻转矩、真磁链摄动、动态电流暂态、传动效率和热/机械限制，不能将表中缺额直接宣布为实机所需扩容值。其用途是说明任务谱和降额设定本身已经给持载能力带来压力；分配策略改变不了给定名义能力的总和，直接削减总供给还会加重共同动量的负向变化。

## 设计输入的处理

1. 将负载日程、参考轨迹、降额幅度/迟报、原始任务误差及完成要求共同作为任务输入，先决定持续180 kN·m是否为必须维持的任务工况。
2. 保留T_e、N·T_e、U指令、τ实际支路的侧别；由τ弹性峰值不能直接倒推一台电机的稳态额定转矩。
3. 6 s RMS与电压利用率只供短任务描述；缺少温度、冷却和工作制数据时不能推连续额定、铁耗或热安全。
4. 继续沿用第一周几何—成组参数接口。R_s、L_d、L_q、ψ、J不能作为相互独立的自由参数同时优化并宣称新电磁设计。
5. Maxwell二维设计创建问题仍未解决，本周未重复探测；未生成M_ref或M_new，也没有把问题未经核实地归咎于许可证。

## 下一阶段的停止/转向点

若第三周式总量治理需要在任务最紧张时削减维持转矩，应先解决任务可行性和共同环支撑，而非继续加大经验裕度。若准入规则始终拒绝所有实质介入，则应将本方案定位为失败机制与有效域研究；不能把退回原基线当成创新收益。

下一阶段可先在已观察开发样本上研究原始任务保持约束与可持续输入能力的联合预测，区分可部署信号与离线真量，再另行冻结全新验证。只有实际支路降峰和原始任务代价同时过门槛后，才有依据继续电机—控制联合优化。不要在本次F验证集上重复搜索到一个“好结果”。
'''
(root/'reports/04_电机任务谱与后续决策.md').write_text(motor,encoding='utf-8')
print('REPORTS_WRITTEN',len(text),len(motor))
