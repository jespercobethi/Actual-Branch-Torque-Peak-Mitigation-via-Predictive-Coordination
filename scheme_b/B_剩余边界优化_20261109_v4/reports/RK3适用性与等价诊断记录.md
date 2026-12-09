# 时间积分方法的实际回读与排除记录

本记录纠正“请求设置”和“实际采用设置”的区别；既有结果文件保持原样。

1. `em/preflight_rk3.py` 请求了 `TimeIntegrationMethod=RungeKutta`，实际电流和有功段铜耗检查通过。但保存的 `.aedt` 中积分枚举仍为 `0`，不能据此认定运行过 RK3。
2. `em/probe_integration_setting.py` 在独立副本上使用原生 EditSetup 接口复查。供应商消息明确提示：含绕组对象的设计不能使用 Runge Kutta，将采用 Backward Euler。详细回读及消息见 `em/integration_setting_probe.json`。旧短程回执的 `PASS_RK3_CURRENT_AND_RESISTANCE_PREFLIGHT` 仅证明电流／电阻预检通过，其名称不能覆盖积分方法的实际回退。
3. 为检查替代表达，另建副本，将 72 个线圈边的匝数乘入规定电流，并保留原几何、材料、磁体涡流和机械运动。第一次诊断因几何辅助函数名称写错而未启动求解；第二次因原生边界类型实际为 `Winding Group`，未删除空绕组组而未通过模型检查。这两次失败均保留。
4. 第三次正确移除绕组组并完成后向欧拉 3 ms 短程对照。其转矩为 130.409326、129.629038、126.294950、124.717821 N·m；与原绕组模型最大差约 0.112 N·m，超过诊断预先设定的 0.02 N·m 门槛。即使差值相对额定研究转矩较小，也未将此诊断改标为通过。没有采用这份模型的长程 RK3 数据。
5. `em/read_direct_diagnostic.py` 仅回读该失败点的标量结果，回读前后项目 SHA-256 相同。原始转矩／铁耗／磁体损耗和回读证明见 `em/direct_current_v3_failed_point_readback.json`。

后续正式细化保持原绕组模型与 Backward Euler 方法，使用新编号 B7 的 0.25 ms／0.125 ms 时间步长及原两级空间网格。原 B6 的磁体涡流时间步长变化 11.96% 保留为未通过；转矩 2%、损耗 5%、电阻 5% 的预声明门槛保持不变。

接口与方法依据：[Maxwell 2024 R2 瞬态求解器设置](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/DefiningSettingsontheSolverTabforTransientSolutions.htm)、[原生 InsertSetup 脚本接口](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/InsertSetupMaxwell.htm)。本机具体限制以原生供应商消息和保存工程的回读为证据。
