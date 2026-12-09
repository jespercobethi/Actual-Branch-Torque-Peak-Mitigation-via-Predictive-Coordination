# 本轮计算与交付完成 — 2026-11-10 v10

**最新覆盖状态：** 下方中途“待完成收尾”条目均已完成。先读00_本轮从这里开始.md、OPTIMIZATION_STATUS_v10.json和reports/续轮优化与验收记录_v10_20261110.md。交付校验_v10_20261110.json状态PASS_THREE_ARCHIVES_CRC_SHA_SOURCE_BUILD_AND_UNPACKED_REPRODUCTION，evidence/package_v10_delivery_process.json实际退出0。三包均CRC/SHA通过，所交付C源码实际重编译、完整W001产品对照及解压后复算通过。源码ZIP是打包时快照，最终进程回执及本完成说明在外部。

原始数据2827文件72579735584bytes已SHA索引。原2352个G1文件及7项G0接受哈希保持。无科学求解任务待重启。全部目标通过仍为false：新开发候选应力4.228446%未达5%且未采用，正式应力仍2.938102%；缓存时序候选4.9135ms被拒绝，默认常规B10合并144000周期最大.9828ms通过；磁链四点验证通过但转矩3点失败，API拒绝未验收转矩；热导模型内优化和115C连续上界通过，真实额定/旧原生heap/冷初始化开放。未启用新控制独立验证种子。

---

## 历史中途状态（只作追溯，勿按其待办重跑）

用户最新要求“继续优化”，延续上一轮五项：控制、软件、时序、经验包络、电磁/热。所有旧G0/G1/v4/v6材料只读。本轮ROOT即本目录；WORK=E:/B_commonmode_energy_model_20261110_v10，results已为显式junction。PARENT=同级B_五项联合优化_20261110_v6，OLD=同级B_剩余边界优化_20261109_v4，G1=同级G1_控制性能修复_20261109_v3，PREV=同级后续修复_控制电磁与热验证_20261108_v1。

先读config/v10_protocol.json、reports/control_stage_aggregate.json、reports/production_profile_selection.json、reports/energy_capability_audit.json。工具tools/run_python.ps1新Tag/Entry，UTF8日志/实际退出；tools/run_matlab.ps1新Tag/Entry，隔离prefs。严禁覆盖运行/已冻结代码或旧结果；新版本新文件/目录。未调用子代理（无授权），无重置卡。memory quick search无相关命中/没用相关memory事实，最终无memory引用。

## 当前结论（科学任务全部结束）

- 控制V10共模扭振阻尼12候选，72改变pilot+2zero；8合格×96=768扩展。没有联合通过。V11有界负载高通残差前馈6候选，36改变pilot+2zero；6×96=576扩展。总18候选、1452改变+4zero=1456执行，只有96唯一旧任务，新增独立控制单位0。新校准/控制验证种子3396100/3396200/3396300未启用。最好轨迹非退化候选lead_f1000_p1，应力重载4.2284456304%、主重载6.8710715267%，仍未达5%。未采用，原正式应力仍2.93810213%。其他轨迹门槛不包括候选新独立时序验收；不得把它写成全验收通过。
- 控制只用原测量、历史、收到容量报告和名义模型；原PI/当前电压/容量/斜率/原始参考及命令冲量账户界保持。lead=activation*eta*(raw_estimated_load-filtered_load)，eta≤1，恒定输入下残差趋零，不是闭环净冲量为零证明。所有metrics.csv为显式重算白名单（control_metrics.py），没有复制基线辅助列。
- 原生产路径升级B10OUT01，保留原wide outer hull、新γ窄区间、10特征domain_code在C循环内计算并进入周期结束前volatile校验和。gamma和域系数原封冻结，原执行器不变。176旧案例全部物理等价、端点/域状态复核通过，新增统计单位0。全周期发现60域外周期；所选保持窗口域外0，初始未知按2记录，不能说全程域内或连续安全。1=确认域外优先于2=未知。
- MATLAB常规B10两次独立96完整C生产+全信号读取+物理校核均实际0，192子进程0。首次v1前端引用目录后缀错误而逻辑失败，保留并以v2新源/新目录修复；旧原生MEXheap未根治。src/run_merged_backend96_v2.m是已验收入口。
- 常规B10两个既定计时对照合并144000周期、含24首周期，无过滤。最大0.9827999473ms，p99见reports/production_profile_selection.json，通过本机循环1ms；IO/分配/初始化在循环外，C初始化最大约15.381ms，MATLAB冷初始化原44.7366ms仍非1ms通过；非硬件WCET。
- 缓存QueryPerformanceFrequency候选数值176等价，但成对72k周期最大4.913500011ms，p99.0466ms，**时序不通过，拒绝，不默认采用，不反复重跑挑值**。config/cached_timer_backend.json仅实验历史；准备过的MATLAB cached会话**未执行**（先失败时序），不要补跑。参考微软官方API：https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancefrequency，查询频率可缓存不等于性能获益必然成立。
- 磁链：用旧17点拟合三次归一化磁共能势（lambda=grad Psi，物理dq共能变化1.5Psi，未知加常数），开发max误差0.7933%、RMS.3663%。9个Bernstein系数矩阵正定，最小特征值0.0004692085H，对代理模型盒[-40,40]×[0,82]给出充分正定性判据，不是实机证明。frozen_energy_map.json在新FEA前冻结。
- 新4个Maxwell工况(-20,20),(-20,60),(20,20),(20,60)每点独立工程，72线圈/静态88对象，实际电流矢量28.28/63.25A<80，求解/保存/关闭/重开/72线圈磁链重提取通过，项目SHA未变。磁链验证max相对误差1.130773%，通过3%门槛；**转矩一致性3/4失败**，即使直接代入FEA磁链理想dq公式仍3点失败，不只是拟合误差。原因未证明，转角/谐波/绕组归一化等需查。禁止把磁链pass当转矩/真实额定pass，originalMf没替换。
- Python em/energy_model_api.py与MATLAB src/energy_flux_model.m提供受限磁链API；energy_torque调用明确拒绝未验收转矩，I矢量>80控制资源拒绝（旧q82/组合89A是辨识样本，不是资源增益）。MATLAB6点与Python对照flux差5.55e-17、L差8.67e-19、能力边界测试实际0。局部(0,80)H与同17点FD参考Frobenius差2.754%，见energy_incremental_calibration_diagnostic.json，仅校准诊断非新独立检验。附加仿射对照在看到验证结果后才算：误差max5.55%，必须标事后诊断，不能宣传预注册对照。
- 热：Schur解析约束a/Ga+b/Gw<=c，目标最坏115C（原假设120C留5C裕度），正凸代理成本Gw/18+Ga/12。fill.5/Gw21.902731/Ga24，成本代理3.216818比旧27/24的3.5低8.0909%；或保持Gw27，Ga21.996941降低环境热导需求8.3461%。温度比旧方案更高但仍115目标，成本不是价格/实测冷却。fill.6点还需+20%铜，不能免费跨资源比较。36工况完整工作制10s80A/50s0A、200rpm，精确周期/能量/步长与独立Radau通过；共同上向量同时压住on/off向量场，模型内连续时间上界≤115C。不是物理实机热额定，材料/冷却/工作制/温限实测仍缺。

## 待完成的收尾

1. index_raw_and_aggregate_performance.py已准备，待/正在调用，核对evidence同Tag进程实际0，生成原始数值与工程_SHA256.json（大数据别复制回D）。模型/控制统计汇总由该工具生成best_candidate_full_performance.json，对照window_cost、原保留actor、开发候选，必须报告RMSE、峰值、完成时间/比例一起，不能只说峰值改善。
2. 原G0/G1最终只读哈希：工具verify_original_preservation.py，Tag original_preservation_v10 已启动shellsession24761，可能早结束；读evidence/receipt与reports/original_frozen_evidence_preservation_final.json，应2352文件10960108788bytes+7G0，无失败。原始源/数据未改，不重跑N200。
3. 数据用户接口test_user_interface已实际0，src/load_v10_case可读production H/Z、控制lead/modal、cached_history（明确rejected）。forecast_scope_status把确认域外置优先，未知不隐藏域外。不要更改冻结资料。
4. 写新机器状态/总报告/用户入口与BASE最新入口（新增/新版本），明确控制5%未过、缓存方案失败、磁链pass但转矩3fail、真实额定/旧heap/冷启动开放。ARS experiment-agent Material Passport；不需要Word或改论文正文。
5. 再做源码/工程/数据ZIP交付，保留所有失败日志和模型，正式生产用常规B10、缓存仅历史。可做小W001完整C复现包，read_b10_output和Γ/域状态已在C输出，不需读者再算；不要把B4当B10。工程包4个原生项目含.aedtresults，D/results→E可见，原始几十GB仅索引；CRC/SHA与真正解压复现要实际验证。打包失败另版续接，不覆盖。
6. 最终简洁中文自包含，链接新报告，必要:codex-annotation{index="1"}，无memory引用。当前没有待重启的科学任务；不要因旧session日志又启动FEA、扫参或cachedMATLAB。后续若用户再要控制算法，联合总需求与分配的两段预测优化是未实施想法（尚无代码/结果，不能写已完成）。
