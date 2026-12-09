from common import *
p=ROOT/'CURRENT_STATUS_从这里继续.md';snapshot=ROOT/'evidence/CURRENT_STATUS_mid_task_snapshot.md';assert not snapshot.exists();snapshot.write_bytes(p.read_bytes())
p.write_text('''# 本轮计算已完成，最终交付从这里读 — 2026-11-10

用户要求继续优化控制、软件、1ms时序、经验包络、电磁/热五项。阅读00_本轮结果从这里开始.md、OPTIMIZATION_STATUS_v6.json、reports/方案B五项优化与独立核验报告_20261110.md。中途checkpoint已保存在evidence/CURRENT_STATUS_mid_task_snapshot.md，不应再按其“运行中”描述重启任务。

ROOT为本目录；WORK=E:/B_five_optimization_20261110_v6，results为显式NTFSjunction。OLD=同级B_剩余边界优化_20261109_v4，G1=同级G1_控制性能修复_20261109_v3，PREV=同级后续修复_控制电磁与热验证_20261108_v1。原G0/G1/v4源与证据未覆盖。全原G1的2352文件10960108788bytes和7G0接受哈希最终只读复核通过。

- 控制30候选：V6六、V7六、V8九、V9九。1620改变轨迹+4零回归，只涉及96个旧任务。所有候选均未通过联合5%主门槛与其他门槛，未采用。V9全部pilot拒绝，没做扩展，不再追加调参。最好保留其他既定门槛的是V7share_e05_g75，应力3.83659838%、主重载6.66011906%，不是独立验证；最高4.69306898%的V6候选有电流/分担失败。原正式控制仍应力2.93810213%、主80重载5.96603651%。新控制校准/验证种子3396100/3396200/3396300未启用，H/Z80未用于控制开发。
- 原型宽CSV复制基线辅助列是实质缺陷。1624原始二进制已逐条重算、纠正1415完成/尾稳时间单元格，最大差.7518s；原门槛所用原始指标核对全部一致，拒绝判定不变。正式只用reports/audited_control_metrics_v2.csv与control_table_audit_and_performance.json，旧宽表历史辅助列无效。最好开发候选应力完成均值4.91624s，window_cost基线4.78184s，不能说全面性能同时改善。
- 软件：现有MATLAB两个独立会话各96个C完整生产+完整信号回读+物理核对，MATLAB两次实际0、192个C子进程0，干净日志。reports/matlab_C_api_acceptance.json。原MEX长批/短批原生heap未根治，不改旧失败状态。settings退出错误和单行容量interp1错误保留，后续声明路线修复。JSON异构cell读取已v2修复，用户reader实际MATLAB0、H001200节点行端点差0，未知context拒绝；改变控制器不静默套用原控制器区间。
- 时序：fast_monitor复用actor传播+互补校正，96等价核对通过。24交替freshprocess、144000周期无过滤且含24首周期；baseline72k p99.01529998ms/max.226400ms，fast72k p99.01510000ms/max.301900ms。都通过1ms，新max更差，不能宣称最大时延改善。原MATLAB冷初始化44.7366ms和硬件WCET未过/未验证。新窄区间另由MATLAB公式读取，C原outerhull字段保留。
- 区间：旧96校准gamma1.1269175240250433，冻结后新H64/Z16共80任务，3948保持窗口19740节点行0miss，宽缩33.4204757%、点RMS降39.4494914%；确认域外0、初始一致性未知80窗口未筛除。原旧56紧区间3miss/不同旧批7miss保留。有限节点经验，不是连续/概率/硬约束证明。
- 热：18设计×9冷却/损耗组合=162（原27是3fill×9）。最少已测可行F50_Gw27_Ga24，铜9.069097kg，名义85.862349C，最坏110.339623C；热导要求较原增加50%/100%，不是免费同资源收益。Radau/能量/步长验证通过，真实材料温度/冷却/工作制/温限和温升仍缺。
- 电磁：正式以em/br_independent_v3_receipt.json为准，三点每个独立项目E:/.../em/br_independent_v3/B6v3_Br100(.090/.085)。均实际80A求解、关闭、重开，差0，项目SHA未变；静态源88对象、72线圈、12PM与原静态完整对象集一致。转矩约130.57765/117.83381/111.21809Nm。剩磁乘数1/.9/.85仅假设，没有Br(T)/退磁额定。不能与旋转场平均121.56Nm混用。
- 电磁失败历史：v1高层材料缓存丢符号小数导致约+1e15A/m和1e12Nm，全部拒绝。v2修复原生signedSI但单工程改材料导致早期解失效，无法全重开，不能作为三点工程交付。QA最初错沿用旋转场89对象；后改为静态源完整对象集对照。v3每点独立项目并逐点save/close/reopen已修复，进程实际0。旧原始项目没改。
- C原始数值区2418文件72976557699bytes已做SHA索引，EM在全部求解关闭后另索引。绝不把几十GB原始数据重复放进源码ZIP。

目前没有科学求解任务待重启。最终打包工具为tools/package_five_item_delivery.py，Tag用新英文，-TaskArguments @('--powershell',实际Get-Process$PID.Path)。它核对全部C源冻结、重编译C示例并全信号比较、解压实际复现，再CRC/SHA压三包。打包成功必须同时有交付校验_v6_20261110.json和evidence/package_five_item_delivery_process.json实际0；不能只看本checkpoint说已算完。若打包失败保留partials/日志，另版续接不覆盖。

最终中文自包含简洁：本轮软件、区间、条件热与可重开电磁工程有新结果；控制5%仍不通过，时序max未改善；真实额定、旧native堆损坏、冷初始化开放。链接新总报告/交付入口，必要时:codex-annotation{index="1"}。未调用子代理、未使用重置卡；memory无相关命中/未采用memory事实，不用memory引用。
''',encoding='utf-8')
print('FINAL_CONTEXT_UPDATED')
