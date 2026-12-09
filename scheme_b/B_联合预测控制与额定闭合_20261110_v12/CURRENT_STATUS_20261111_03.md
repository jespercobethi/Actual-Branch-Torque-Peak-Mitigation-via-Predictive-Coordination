# 2026-11-11 实时修复交接

**本文件已被CURRENT_STATUS_20261112_r1.md替代。用户指定的一轮完整验证已完成，占23.46GiB；软件与时延通过，但独立应力S012反速与10个窄包络域内节点仍未通过，未采用新候选，未继续开新轮。**

**用户最新明确要求：当前段结束后先暂停，盘点磁盘并估计后续需求。shorter_delay_screen_v35已正常结束（0），当前实验状态USER_PAUSED，见config/experiment_pause_20261111.json。不得开启旧96扩展、新校准或新独立验证，除非用户随后明确恢复。磁盘只读盘点完成，见reports/实验磁盘占用盘点_20261111.json与实验磁盘占用与后续预算_20261111.md。最近shortdelay_s875/s900通过旧S16+V039/V067+三个明确失败案例筛查，尚未完整旧96与新独立验收；第三批3398xxx未使用。**

**存储更新：本轮C盘9个实验目录已迁到E:/B_scheme_workspaces_C_to_E_20261111_v1，C盘原目录已清除且未留联接。下文所有C盘工作路径只代表历史位置，必须通过config/active_storage_no_C_20261111.json解析当前E路径。后续只用D/E，统一run_python_noC.ps1/run_matlab_noC.ps1，临时文件也在E。迁移后主程序3任务及实验后端复跑通过。当前新试验在该E根目录/future_experiments；第三批独立种子3398xxx仍未使用。**

当前任务：用户要求继续完成“控制5%和完整电磁/热额定”。用户明确选择当前80 A相峰值、200 r/min、200 V直流母线，设计级条件仿真验收；没有实机材料/冷却资料，不能声称真实额定。

**设计级条件仿真已通过**：reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json及说明_v3.md。静态3网格、增量L3网格差0.095147%、转动时步/损耗和4新局部角度点通过。热FVM三网格×9组合与独立Robin解析解温升差0.004281%，含R120和20Hz铜耗的最坏温度上界114.592953℃；热电阻下电压矢量峰34.04213 V。原四节点平均温升比较11%～18%失败保留，最终用已独立验证的分布式热模型。材料温变/退磁、实测热额定和机械强度没有验收；原M_f控制与新设计M_d未混合。

**控制仍未完整通过，不能采用新控制器**：

- V17旧96曾过联合门槛，第一批新80/16(seed3396200/3396300，校准3396100)降峰7.65%/5.91%但电流/跟踪/反转失败；reports/new_acceptance_decisions.json。
- V25旧96应力5.06%、主组6.84%、其他通过，名为recoverymargin_u625_m30。其容量均衡回退baseline、非均衡强制原盒/斜率/冲量、预测峰值/份额保护恢复。
- V25第二批新80/16(seed3397200/3397300，校准3397100)主组全部通过，应力降峰5.75%，唯S011反向速度增量0.0625398784°/s>0.05失败；reports/new_v25_acceptance_decisions.json。两批都必须保留为失败，不可把单独5%通过替代全部G1。
- 原window_cost C端口已与旧96原MAT结果逐项核对通过。旧N200未重调/重跑。
- V25 MEX在现用E:/matlab R2021b两独立会话36000帧通过，实际退出码0，电流差约1e-10 A；但政策独立门槛失败，src/+bfinal和config/final_full_pipeline.json仅实验接口，不能称最终采用。完整新串行链路正式时延尚未验收。冷IO/分配不能算1ms循环，不能称硬件WCET。
- V26强恢复4候选旧96均失败（应力4.54%/4.01%及其他退化）。V27联合3输入恢复QP采用修复后的qp5_feasible.h，在旧6试验过但3个失败案例回归反转仍失败，未做旧96扩展。其新约束构造尚未独立SciPy验证，不能生产采用。
- V28调整参考治理抗饱和反馈，小样本/失败案例未联合通过，没有开启新种子。源码和失败保留。
- 当前V29：使用已审计V25相同控制方程，测试protectedminimax份额0.875/1.0与恢复内部峰值预算0.004/0.005，util0.625，保留原实际门槛/资源/参考/账本。tools/build_full_allocation_v29.py，work=C:/Users/xuan1/Documents/B_G1_full_allocation_20261111_v29。待旧6+三个明确失败案例回归，再旧96扩展。不得仅因数值进程0而算性能通过。

**下一批独立3398100/3398200/3398300仍未使用并锁定**。必须先新候选旧96全部联合通过+明确失败回归通过，冻结政策后才校准24和新独立80+16。失败的两批只作为明确标记的已观察回归，不能重复称独立。

后续正式时延：最终政策还需绑定其新24校准，完整actor+所有预测/包络/10域标志+10串行currentPI的p99≤0.8ms/max≤1ms；包含全部进程首周期、不删异常值、不择优重跑。正式时延前确认自有场求解/归档已结束。

数据：

- ROOT为本目录；早期WORK=E:/B_joint_prediction_rating_20261110_v12。
- V25第二批输入D:/B_fresh_inputs_20261111_v25；校准raw D:/B_fresh_calibration_20261111_v25；验收raw E工作路径/new_acceptance_v25。
- C盘剩余空间充足，后续raw用C:/Users/xuan1/Documents/B_G1_…；D仅约1GB，E归档后约11GB，避免继续挤满。
- holding/force旧864raw和extended_lead/early_credit旧1728raw均已逐文件SHA无损ZIP归档；evidence/rejected_raw_archive_manifest_v2.json与_v25.json及reports/rejected_raw_storage_migration_v2.json与_v25.json。只移除本轮已验证ZIP中的解压副本，父级G0/V10等冻结证据不动。
- QP5曾有近似步长判相等导致违约，qp5_feasible.h修复，200独立凸QP+原失败夹具通过。原有失败源码/夹具/日志保留。后续新增QP约束若要生产采用还需独立验证。

工具：Python用PREV/.venv；tools/run_python.ps1与run_matlab.ps1真实退出码日志，Tag不能重复；MATLAB -batch保留b4_settings=settings并用新隔离prefs。没有使用子代理、没有创建goal、没有改memory。
