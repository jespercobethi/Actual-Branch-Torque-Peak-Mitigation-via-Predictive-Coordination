# 五项优化续接状态 — 2026-11-10

用户最新要求：继续优化控制、软件、1ms时序、经验包络、电磁与热五项。主任务仍在执行，不能只整理旧报告。原v4交付和全部原G0/G1均只读。本轮ROOT即本目录；WORK=E:/B_five_optimization_20261110_v6；OLD=同级B_剩余边界优化_20261109_v4；G1=同级G1_控制性能修复_20261109_v3；PREV=同级后续修复_控制电磁与热验证_20261108_v1。

工具入口：tools/run_python.ps1 -Tag全新英文Tag -Entry相对路径。Python=PREV/.venv/Scripts/python.exe。tools/run_matlab.ps1同样新Tag/Entry，隔离prefs，仅官方batch，不改安装/设置/授权。禁止覆盖运行/已冻结脚本。无子代理授权，未调用子代理。没有使用/更新相关memory；不用memory引用。最终如回应原批注可用 :codex-annotation{index="1"}。每60秒内提供有意义进度。

## 已完成

- config/v6_protocol.json为五项初始事前协议，原源保持不变。30个控制候选：V6峰值LP6个，V7名义分担RMS保护6个，V8近限值激活9个，V9带宽/速度权重9个。独立200个SciPy HiGHS LP核对通过，最坏差.05493Nm；独立200个Brent分担保护核对通过。
- V6:6×6pilot=36改变轨迹+1零回归。4个合格候选完整原观察96=384轨迹。全部joint失败。最高应力4.69306898% (peak_f1_g50)，主验证电流/分担门槛失败；peak_f0_g50应力4.632612%但V035分担RMS恶化24.29074%。f0_g25保留全部不退化但应力3.55819%。reports/control_extension_decisions.json。
- V7:6×6pilot+1zero，6×96=576改变轨迹，全部失败5%主门槛。最好保持全部不退化的share_e05_g75应力3.83659838%，主重载6.66011906%；仍未采用。reports/v7_control_extension_decisions.json。
- V8:9×6pilot+1zero，5合格×96=480改变轨迹，全部joint失败。near_t60_g60应力3.99908%且主组分担失败，其余更低。reports/v8_control_extension_decisions.json。
- V9:9×6pilot+1zero，ALL9因分担/误差/反向门槛拒绝，**不得运行完整扩展**。reports/v9_pilot_*.json，evidence/weights_pilot_v9_process.json实际0。需补一个“无扩展/无采用”阶段总结（还没写）。有限最后网格协议，不再自动新增调参阶段。
- 合计本轮30候选，180改变pilot+1440改变完整观察=1620改变轨迹，另4零回归=1624控制执行，只有96个唯一旧任务，新增独立控制单位0。全部未采用，原正式控制仍应力2.93810213%、主80重载5.96603651%。新控制校准/验证3396100/3396200/3396300未启用。新H/Z80区间任务未用于控制开发。
- 区间：calibrate_intervals.py用旧W40/T16/R24/Q16共96校准，gamma=1.1269175240250433 (1.02*max normalized residual)。第一导出器不支持单行容量表而逻辑失败；修复v2常量重复后新80 H64/Z16导出actual0，完整C80 actual0，独立raw/forecast审核actual0。reports/interval80_acceptance.json：3948窗口，19740节点行，零miss，宽20440.55699vs30700.96581Nm，缩33.42047570%；点RMS1856.04358vs3065.28157，降39.44949142%；完成/尾稳80/80。间隔仅held-input离散节点经验，不是连续/物理硬约束或正式conformal概率证明。reports/interval80_feature_domain_audit.json确认域外0、未知初始80窗口，未筛除。新窄区间目前在Python审计/CSV实现，还需给用户便捷MATLAB公式函数/数据读取器；C原二进制保留旧outerhull，不要改名说已集成新窄区间。
- 软件：src/run_c_backend96.m，由现有MATLAB R2021b调用新fast Cexe每次完整生产，再完整读/物理校核，不加载MEX。两次独立会话各96，MATLAB实际0，192Cchildren0且fullarray一致，干净退出。reports/matlab_C_api_acceptance.json和api_and_interval_domain_audit实际0。原native MEX长批/短批堆损坏依然未修复，不重标旧失败。首个开发输入导出无settings对象会出现exit Settings逻辑错误但exit0，此条不能称干净通过；后续持有b4_settings=settings正常。reports/export_v1_diagnostics.json记录两个v1缺陷，源/日志保留。
- 时序：fast_monitor只复用actor传播+3维高频修正，策略不变。全部96物理数组exact、预测/包络<=1e-4，reports/fast_monitor96_equivalence.json通过。24次交替B/F/F/B新进程，6cases×4，144000周期无过滤且含24首周期：baseline72k p99.01529998 max.226400ms，fast72k p99.01510000 max.301900ms，两者1ms通过，新max未改善。reports/paired_timing_acceptance.json实际0。原MATLAB冷初始化44.7366ms仍未关闭，不是硬件WCET。
- 热：thermal/robust_cooling_design.py实际0，18设计×9组合=162（原27指3fill×9，不是27独立不确定组合；脚本已明确）。reports/robust_thermal_design.json最少铜优选F50_Gw27_Ga24：fill.5，铜9.06909696kg，Gw27W/K(+50%)、Ga24W/K(+100%)；名义85.862349℃，最坏冷却.5/损耗1.2为110.339623℃；Radau/能量/步长通过。不是同冷却资源免费收益，实际冷却/温限/工作制/材料温度/实测评级仍缺。
- 旧crash dump发现AddOn/http/libxml2后台栈仅定位线索，不是已证明根因。官方MATLAB文档明确R2025a以前Windows不支持-nojvm，因此没用。报告可引用https://www.mathworks.com/help/matlab/matlab_env/startup-options.html。旧U7授权状态只是读了11月6历史记录，未本轮复测，不要宣称当前授权状态/更改授权。

## 唯一可能尚运行的科学任务

电磁Br敏感性v2：Tagbr_sensitivity_v2，shell session97566，em/solve_br_sensitivity_v2.py，Maxwell独立复制项目E:/B_five_optimization_20261110_v6/em/br_sensitivity_v2/B6_Br_sensitivity_v2.aedt。三点1/.9/.85，actual80A，静态原角度，2mm/.2mm，原0.5%能量收敛，逐点900s租约。最后日志已第三点111.21808682Nm并保存，可能仍在关闭桌面；需poll实际退出0并em/br_sensitivity_receipt_v2.json。
 - v2物理值：Br1 torque130.57765373712，.9 torque117.833814993341，.85 torque111.218086823874。原MS dq80基准130.57765，v2基准1%门槛通过。它不是旋转场121.56Nm的平均值，不能混用。
 - 新扫描v1实质错误：高层材料value读取损坏signed decimal，保存成约+1e15A/m（应为-9e5A/m），转矩1e12Nm，虽然进程0/能量收敛，**全部拒绝**。reports/br_v1_rejection.json。旧v4项目没动。
 - v2修复读取原生aedt材料块精确signed SI，直接set_magnetic_coercivity，保存后逐12PM原生SI核验，再求解；1点基准先≤1%再继续。三个剩磁乘数仅假设，缺Br(T)/Hc(T)，不能映射真实温度/退磁/热额定。

## 剩余收尾（不要再调参）

1. pollBrv2 actual0，独立检查native项目SI、3点基准/方向/电流、原源SHA未变；拒绝v1绿process状态，保留清晰override。
2. V9无扩展总结；聚合30候选/1620改变+4zero，最好不退化3.8366%和绝对最好4.693%有副作用，原控制无采用。完整性能表按原始CSV/数据复算峰值、RMSE、完成时间/完成比例，不能用新监测性能当执行控制提升。
3. 新窄区间MATLAB函数，简单读取bin+metadata的用户入口（可复制旧src/+csimpost/read_output.m为新本地read_csim_output.m，避免依赖整旧包）；说明旧C输出outer仍为原保守hull，新calibrated_lower/upper另算不要覆盖。
4. 最终全原G0/G1只读哈希复核。旧工具OLD/tools/verify_original_frozen_evidence_final.py可复制到本ROOT新名字执行，因为父路径相同，写本ROOT新report，不触碰OLD。需要2352文件10960108788bytes+7G0通过。
5. 本ROOT根入口/机器状态/五项总报告、阶段与失败清单；用ARS experiment-agent Material Passport、有限证据边界。无需Word（当前任务是研究程序/验证）。添加BASE下新“最新五项优化结果_20261110.md”入口，不能改旧v4被冻结入口/ZIP。
6. 可建立本ROOT/results NTFSjunction→WORK，明确E存储。原始数据几十GB，做SHA索引不要再复制成巨ZIP。源码/配置/日志/报告和小C复现包可ZIP，不覆盖旧v4包。工程v2单独可归档，排除lock/cache，CRC/SHA和解压复现需实际通过。无删除/移动旧证据。
7. 最终中文自包含简洁：本轮软件与区间/条件热有改善；控制5%仍不通过；时序新p99略降max更差都通过；实际电磁Br敏感性数值通过但真实额定/冷启动/旧native缺陷开放。链接新目录总报告；明确不是全部关闭，必要annotation1。无memory引用。
