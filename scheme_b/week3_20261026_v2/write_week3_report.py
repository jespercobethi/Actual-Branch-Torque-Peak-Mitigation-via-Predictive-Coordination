from pathlib import Path
import json,csv

root=Path(__file__).resolve().parent
s=json.loads((root/'results/week3_summary.json').read_text('utf-8'))
groups={g['variant']:g for g in s['groups'] if g['split']=='validation_fresh'}
names={'terminal_frozen':'原终点基线','window_cost':'无输出界窗口','w2_peak80':'第二周硬界+回退',
       'recover_nominal':'固定总量恢复/零裕度','govern_nominal':'总量治理/零裕度',
       'recover_empirical':'固定总量恢复/经验裕度','govern_empirical':'总量治理/经验裕度'}
def table(headers,rows):
    return '\n'.join(['|'+'|'.join(headers)+'|','|'+'|'.join(['---']*len(headers))+'|']+['|'+'|'.join(map(str,r))+'|' for r in rows])
avg=table(['策略','均值峰值 kN·m','原始参考RMSE °','末端入带条数/8','旧阈值失败条数/8'],[
    [names[v],f"{groups[v]['mean_tau_peak_Nm']/1000:.6f}",f"{groups[v]['mean_angle_rmse_deg']:.6f}",
     int(groups[v]['sum_tail_settled_observed']),int(groups[v]['sum_legacy_software_failure'])] for v in names])
raw=list(csv.DictReader((root/'results/all_main_metrics.csv').open(encoding='utf-8-sig')))
heavy=[]
for cid in ('W003','W007'):
    sub={r['variant']:r for r in raw if r['case_id']==cid}
    baseline=float(sub['window_cost']['tau_peak_Nm'])
    for v in ('window_cost','recover_nominal','govern_nominal','recover_empirical','govern_empirical'):
        r=sub[v];pk=float(r['tau_peak_Nm'])
        heavy.append([cid,names[v],f'{pk/1000:.6f}',f'{100*(pk/baseline-1):+.3f}%',f"{float(r['angle_rmse_deg']):.6f}"])
heavy=table(['样本','策略','实际峰值 kN·m','相对窗口基线峰值变化','原始参考RMSE °'],heavy)
diag=list(csv.DictReader((root/'results/fresh_trajectory_audit.csv').open(encoding='utf-8-sig')))
same=max(float(r['max_command_difference_vs_window_Nm']) for r in diag if r['variant']=='recover_nominal')
samex=max(float(r['max_state_difference_vs_window']) for r in diag if r['variant']=='recover_nominal')
events=table(['策略','恢复更新数','改变总量更新数','收紧硬界未满足更新数','实际1 ms包络外更新数'],[
    [names[v],int(groups[v]['sum_recovery_steps']),int(groups[v]['sum_total_governance_steps']),
     int(groups[v]['sum_final_tight_hard_infeasible_steps']),int(groups[v]['sum_executed_1ms_uncovered_updates'])]
    for v in ('w2_peak80','recover_nominal','govern_nominal','recover_empirical','govern_empirical')])
resources=table(['策略','负载机械功均值 J','输入电能均值 J','单轨迹P95控制耗时的均值 ms'],[
    [names[v],f"{groups[v]['mean_load_work_J']:.3f}",f"{groups[v]['mean_energy_input_J']:.3f}",
     f"{groups[v]['mean_instrumented_full_control_p95_ms']:.3f}"]
    for v in ('window_cost','recover_nominal','govern_nominal','recover_empirical','govern_empirical')])
sens=table(['策略','平均峰值 kN·m','原始参考RMSE °','旧阈值失败条数/2','数值回退更新数'],[
    [g['variant'],f"{g['mean_tau_peak_Nm']/1000:.6f}",f"{g['mean_angle_rmse_deg']:.6f}",
     int(g['sum_legacy_software_failure']),int(g['sum_numeric_failure_steps'])]
    for g in s['groups'] if g['split']=='sensitivity'])
text=f'''# 第三周结果：实现完成，当前治理策略未取得有效降峰

日期：2026-10-26。结论适用范围：固定M_f假设模型、冻结共同控制器及权重、指定研究任务与数值峰值界。原始轨迹和不利结果全部保留。

本周完成两阶段统一松弛恢复、可行总量治理、按预测节点校准的绝对误差裕度，以及开发/校准/新验证分离。共运行**182条6 s轨迹**：v1的98条、修复版v2的84条。没有任务级FAILED记录。v1出现2883次数值回退，作为失败实现保留；v2新增84条中数值回退为0。

**性能结论是负的。** 固定总量恢复把不可行程度显式量化，但未取得需要的降峰；总量治理在最终两个重载样本上都提高了实际峰值，并明显损害原始任务跟踪。加入经验裕度后退化更严重。本周不能将“电机—控制协同降峰”或“鲁棒支路约束满足”写成已验证贡献。

## 1. 最终新验证组（W001—W008）

每类2条，共8条，每策略均为相同对象/事件/噪声的配对运行。平均峰值是“先对每条轨迹取峰值，再对8条取均值”，不是8条轨迹共同的最大值。

{avg}

无输出界窗口、第二周80 kN·m硬界回退、固定总量零裕度恢复三者在这8条轨迹上指标一致。进一步逐点核对：recover_nominal相对window_cost最大指令差为{same:.3g} N·m，最大状态差为{samex:.3g}。该结论只针对本批样本，不是全部工况等价定理。

“旧阈值失败”沿用原项目的电流、速度、跟踪和数值回退判据，不是机械峰值界验收。基线旧阈值通过但仍有2条重载轨迹超过80 kN·m；二者不能混淆。未在6 s末端观察到稳定入带的样本保持删失。

## 2. 两个预先定义的重载样本

{heavy}

W003在经验裕度治理下的峰值出现在3.9213 s，峰值瞬间原始参考误差约−5.0829°；W007对应峰值出现在3.1562 s，叶片速度约−6.7383°/s。完整曲线显示治理后的总指令反复削减，伴随叶片倒退及后续转矩振荡。现有对照支持“当前治理组合使本模型中的闭环表现恶化”，但尚未将参考authority反馈、短时域偏差、输入变化率等因素逐项做因果解耦，不能把全部退化武断归因于一个参数。

## 3. 松弛、治理和实际误差不能混为一谈

每策略共48000次协调更新。以下是更新计数，不是独立实验重复：

{events}

固定总量/经验裕度增加了需要放松的约束次数，但几乎没有降峰收益。总量治理可以在当前预测问题中选择较低的最小松弛，然而它也改变后续闭环状态，故不能将同一状态下的优化优势推为整条轨迹的性能优势。正松弛表示收紧输出硬界没有满足；基础输入盒仍可满足。

最终56条新验证轨迹的基础输入和总和残差最大为5.854×10⁻¹¹ N·m，数值回退为0。这是软件层面残差核对，不等于实际支路力矩遵守机械安全界。五个预测节点的约束也不保证节点间连续时间无越界。

## 4. 误差包络：同一规则在不同状态分布上的结果

校准380个窗口、1900行窗口×节点数据，节点裕度分别为16.808475、16.177824、14.960739、11.334311、12.802206 kN·m，倍率1.10，v1/v2文件逐字节一致。

- 第一批V验证：1900行中5行超包络，8条中2条至少一次未覆盖。各行含三个支路，判断任一支路超出即未覆盖。
- 最终W验证的window_cost保持输入窗口：379个窗口、1895行，全部落在包络内，8条均覆盖。
- 最终W的实际执行1 ms误差：window_cost和两种固定总量恢复均8/8轨迹覆盖；govern_nominal与govern_empirical均仅6/8轨迹覆盖，分别有1228和2512次更新出现包络外误差。

**基线状态上的经验覆盖不能直接迁移为治理策略的闭环误差保证。** 两批验证结果均保留；不能只展示W基线“全部覆盖”，也不能用大量相关时间点构造虚假的高置信覆盖率。1.10倍最大值不是经过证明的鲁棒集合。

## 5. 任务和资源代价

{resources}

负载功为带符号机械功；倒退运动可使其变小甚至为负，不能解释为节能或更高效率。原始任务明显不同，当前数据不支持等任务/等资源下的治理优势。耗时为双进程桌面仪器化诊断值，不是总体P95，更不是硬实时WCET。各轨迹原值在CSV中。

60 kN·m的两条观察重载敏感性结果：

{sens}

60 kN·m治理虽然平均峰值下降，但仍超过该研究界，原始任务误差严重增大，两条均触发旧阈值失败。因此不能选取这个降峰数字作为方法有效的正面证据。

## 6. 实现、回归与冻结检查

- 两阶段/治理求解核对477/477通过；包括解析退化例、独立quadprog对照及治理最优松弛不增检查。
- 在1077个v1数值失败状态上重放，v2数值失败0；原失败日志和检查文件保留。
- 第二周基线完整轨迹回归{s['baseline_regressions']}组通过，最大状态差{s['regression_max_state_difference']:.3g}，实际转矩差{s['regression_max_tau_difference_Nm']:.3g} N·m。
- {s['terminal_diagnostic_trajectories']}条终点基线轨迹逐时刻核对辅助末节点预测，最大误差{s['max_terminal_diagnostic_error_Nm']:.3g} N·m。第三周修复节点变量被积分步长覆盖的日志问题；第二周源文件未改。
- 第二周284个受检文件哈希未变；v1的116个、v2的120个运行前冻结源/配置文件均未改变。结果汇总、绘图和补充复验脚本在冻结后另加，最终文件清单单独记录。
- MATLAB退出时的既有Settings错误及矢量图导出警告保留。所有完成结论以任务回执、原始数据、检查结果为据，不声称运行环境无警告。

## 7. 图表与原始证据

图1：最终8条新验证轨迹的峰值、原始参考误差、共享误差以及保持输入窗口的误差包络。图2：两个预定义重载样本的实际峰值包络、叶片角度和总指令。PNG已目视检查，同时提供可编辑MATLAB FIG及PDF。

- [新验证总览](figures/fresh_validation_overview.png)
- [两条重载轨迹](figures/fresh_heavy_case_traces.png)
- 逐任务数据：results/main/；追加60 kN·m恢复复验：results/sensitivity_repair/。
- 汇总：results/week3_summary.json、summary_by_split_method.csv。
- 新验证逐例配对差：results/paired_fresh_vs_window.csv；旧V观察复验差：paired_observed_V_vs_window.csv。
- 保持输入窗口误差和反事实轨迹：results/validation_fresh_margin/；校准及原V验证位于v1的相应results目录。

本周没有新增电机几何、电磁场解、热模型、可用机械额定值或实机试验。电机参数及侧别契约见01报告；未闭合量仍未闭合。下一步应先解释和抑制治理造成的闭环退化，再考虑优化设计；第四周安排见04报告。
'''
(root/'reports/03_第三周数值结果与边界.md').write_text(text,encoding='utf-8')
print('REPORT_WRITTEN',len(text))
