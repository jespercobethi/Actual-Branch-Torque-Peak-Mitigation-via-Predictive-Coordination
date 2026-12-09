# B方案第三周：修复版v2与新留出验证

推荐先看 `reports/03_第三周数值结果与边界.md`。本版执行84条新轨迹：main中82条，sensitivity_repair中2条；连同v1共182条。控制参数和经验裕度保持冻结。当前治理策略在两个新重载样本中失效，不能作为优选控制方案。

## 文件入口

- `matlab/+bweek3/`：预测约束恢复、总量治理、校验LP、控制器、仿真器与评价函数。
- `vendor/source/`：原冻结模型；`dependency/week2_matlab/`：第二周依赖副本。
- `config/protocol.json`、`prepared_jobs.mat`：实际主批次配置；`sensitivity_repair_jobs.mat`：追加两条原定敏感性复验。
- `config/calibrated_margin.json`：v1校准后冻结并原样复用的裕度。
- `results/main/`、`results/sensitivity_repair/`：原始MAT、逐任务CSV和DONE/FAILED回执。不存在任务级FAILED，性能失败仍保留在指标中。
- `results/observed_comparison_with_reused_baselines.csv`：包含v1来源路径的观察样本对照表，复用不等于重跑。
- `results/validation_fresh_margin/`：W组保持输入误差审计和反事实轨迹。
- `reports/figures/`：两套PNG/PDF及可编辑MATLAB FIG。
- `evidence/`：运行前源快照、SHA-256及最终源审计；`logs/`保留警告和失败探测。

## 查看和复核

本机环境：MATLAB R2021b，Optimization Toolbox；MATLAB程序 `E:/matlab/bin/matlab.exe`。仅汇总/清单脚本使用Python标准库，不需要NumPy。

MATLAB命令（先把本目录matlab加入路径）：

```matlab
addpath('D:/三电机设计与实际支路峰值约束/week3_20261026_v2/matlab');
check_week3_reproduction;  % 477项求解检查，使用最终主任务的名义参数
audit_fresh_trajectories; % 已完成W轨迹的输入残差与指令差核对
plot_week3_results;       % 从已保存结果重建图表
```

最初的check_week3.m作为执行源冻结保留，它在重排v2任务表前执行；最终任务表calTasks为空，因此复现时请使用check_week3_reproduction.m。两者测试内容相同，只更换名义控制器配置的读取入口。

原任务批次入口为 `run_week3_batch('main',worker,nworkers)`；DONE或FAILED任务会跳过，不自动覆盖/重试。追加两条复验入口为 `run_sensitivity_repair`。本目录已经完成，不需要再次运行。若重新生成轨迹，使用 `replay_in_new_folder.ps1` 创建一个全新目录，保持原始结果不变。

汇总脚本 `build_week3_summary.py`、报告生成脚本 `write_week3_report.py`读已保存指标；前者会同时重建v1的派生汇总，原始逐任务文件不改。图表与摘要为派生材料，原始MAT是时间历程证据。

## 复现依赖和边界

本地复现保留对同级v1校准文件和 `D:/三电机设计与实际支路峰值约束/week2_20261025_v1` 旧回归轨迹的引用，准确路径写在protocol.json。轻量ZIP不含results中的原始MAT，不能单靠轻量ZIP完成所有数据回归；完整原始数据留在D盘。配置中已保存全部执行参数，不用重新抽种子。

所有限值均为研究数值输入，电机参数不是已辨识实机参数。没有新电磁场解、热定额或实际设备实验。桌面控制耗时包含诊断且并发执行，不能用作硬实时证明。
