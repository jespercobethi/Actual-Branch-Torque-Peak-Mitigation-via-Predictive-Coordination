# B方案第四周：机制诊断与受限治理验证

日期：2026-10-26。推荐先读reports/03_第四周结果与机制结论.md。全部工作仍是M_f假设模型上的MATLAB试验；新方法是否有效以原始任务和实际支路峰值共同门槛判定。

本目录包含176条6 s轨迹：observed_baselines8、ablations16、development24、calibration8、context_development24、validation96。最终验证为16个新对象/事件/噪声组合×6策略。所有阶段DONE/FAILED回执均保留；性能失败不从汇总删除。

## 主要文件

- `reports/01_第四周算法与机制协议.md`：受控消融、动量恒等式、准入/凸组合、上下文包络和文献边界。
- `reports/02_第四周试验与复现协议.md`：样本、种子、综合门槛及11项统计解释核对。
- `reports/03_第四周结果与机制结论.md`：全部结果、未介入解释及不利结果。
- `reports/04_电机任务谱与后续决策.md`：短任务电流/转矩/电压统计和条件性持载能力检查。
- `results/week4_summary.json`、`summary_by_split_method.csv`：机器可读摘要。
- `results/predeclared_decision_gate.csv`、`paired_validation_vs_window.csv`：预定门槛及逐样本配对差。
- `results/events/`：24条1 ms时间轴、事件索引、供给缺额与动量平衡核对；真量仅用于离线诊断。
- `results/calibration_windows/`、`validation_windows/`：保持输入的反事实窗口和误差表，后者覆盖所有96条策略轨迹。
- `results/motor_task_spectrum.csv`：16个基线样本的48条支路记录，不等于48个独立试验。
- `reports/figures/`：PNG/PDF及可编辑MATLAB FIG。
- `evidence/`：进入第四周时的第三周哈希、运行前执行源快照及最终交付清单。

## 程序与复现

MATLAB程序位于matlab/+bweek4；冻结第三周依赖在dependency/week3_matlab，第二周依赖在dependency/week2_matlab，原模型在vendor/source。本机使用E:/matlab/bin/matlab.exe（R2021b）及Optimization Toolbox。Python派生汇总仅用标准库。

```matlab
addpath('D:/三电机设计与实际支路峰值约束/week4_20261026_v1/matlab');
check_week4;                  % 已观察状态上的214项控制器检查
extract_week4_events;        % 重建事件/动量核对，读24条已存轨迹
audit_week4_validation;      % 逐点指令差、输入残差、电机任务谱
plot_week4_results;          % 从已存汇总和时间轴重建图表
```

阶段入口是run_week4_batch(stage,worker,nworkers)，已有DONE或FAILED会跳过，避免覆盖证据。重新生成全套轨迹时使用replay_in_new_folder.ps1，目标目录必须尚不存在。该脚本复用已冻结校准值，不在复现过程中重新选择裕度。

build_week4_summary.py必须等全部窗口审计和audit_week4_validation完成后运行；write_week4_report.py随后生成结果和电机说明。本轮一次派生汇总在逐点审计尚未结束时因缺少审计JSON退出，等待审计完成后重建；原轨迹和控制器未改、未重跑。

## 数据和结论边界

原始MAT仍在D盘，轻量ZIP不包含results中的MAT。完整复跑的历史基线回归还依赖protocol.json指向的第三周原始轨迹；仅有轻量包不足以做全部历史数据回归。样本的完整参数已存于config/prepared_jobs.mat，无须重新抽取。

0次数值失败不等于性能有效，未实际介入不等于取得主动降峰。包络的有限样本覆盖不等于真实支路安全界；软件耗时不等于硬实时。MATLAB既有Settings退出警告保留。电磁设计、热模型、机械限值来源和Maxwell接口问题没有被本周MATLAB结果替代。
