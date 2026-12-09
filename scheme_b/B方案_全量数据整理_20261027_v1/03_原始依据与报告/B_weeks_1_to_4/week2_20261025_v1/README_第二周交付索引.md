**B方案第二周交付索引**

日期：2026-10-25。M_f主线实现与开发验证已完成；当前名义约束原型未达到降峰目标。Maxwell场参数提取尚未完成。

|交付|状态|
|---|---|
|多节点预测、输出不等式、可行性及名义原型|已实现|
|实现/记录检查|605项通过，另有6条完整旧轨迹回归通过|
|短窗诊断|36快照、108反事实窗、108可行性组合|
|闭环开发试验|8任务×5方法=40条完成，原始数据全部保留|
|共同限值评价|120行，所有方法使用同一评价限值|
|实际降峰收益|未达到约5%门槛；负结果与回退保留|
|Maxwell|独立Desktop启动成功，2D设计接口失败，未做场求解|
|新电机设计/鲁棒恢复/正式确认|未完成，不计为本周成果|

先读[第二周数值结果与边界](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/03_第二周数值结果与边界.md>)，再读[算法与协议](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/02_算法与冻结试验协议.md>)和[第三周接续](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/04_第三周接续清单.md>)。

**已运行入口**

- matlab/run_unit_checks.m：独立数值与旧映射检查。
- matlab/run_prediction_diagnostics.m：短窗误差通道与快照可行性。
- matlab/run_closed_loop.m：任务运行及断点跳过；40个任务回执已齐全。
- matlab/postprocess_week2.m：共同限值、结构必要条件、峰值时刻与图件。
- matlab/audit_feasible_excess.m：名义可行时真实越界的幅值检查。
- matlab/run_parameter_contract_checks.m：名义参数/惯量接口核对。

输出CSV见results各子目录，原始新轨迹见results/closed_loop_v1/*.mat，独立短窗状态见results/prediction_diagnostics_v1/counterfactual_snapshots.mat。图件同时保留PNG、PDF和MATLAB FIG。

不要直接重跑已有固定输出目录的检查脚本。复现请使用reproduce_week2.ps1生成新的目录，或复制代码/配置到新根目录。脚本仍依赖协议中列出的原冻结配置和少量源轨迹用于回归；源码与报告轻量包不复制这些外部冻结MAT。

当前all_metrics.csv是40条唯一任务记录。all_metrics_before_dedup.csv仅作汇总缺陷留档，不用于结果。第一周数值内容保留，峰值摘要仅生成时间更新已登记且未回滚；冻结源码核对见交付验证记录。
