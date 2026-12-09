# 本轮运行与复核入口

先看`00_修复结果与剩余边界.md`和`01_本轮缺陷状态.json`。本轮没有声明G1/G2/G3全部通过；原G0通过回执仍在原冻结目录。

| 内容 | 已执行数据及回执 |
|---|---|
| 32个新开发任务、两轮方法 | results/development_round1、development_round2、development_extended；每条MAT旁有DONE及SHA256 |
| 72条原始轨迹独立核查 | reports/control_development_audit.json、paired_development.csv、energy_ledger.csv |
| 五工作点线性FE提取 | em/working_point_receipt.json、conditional_motor_grouped_export.json |
| 库材料非线性FE、三网格 | em/nonlinear_library_receipt.json、NL_*_convergence.txt |
| 真实工程和完整原始场结果 | em/ANSYS完整归档/linear 和 nonlinear_library |
| 英文路径恢复重开结果 | em/archive_reopen_receipt.json；具体restore_project见evidence/ansys_archive_receipt.json |
| 条件性热模型 | thermal/library_v2/thermal_checks_with_periodic.json、温度及连续工况CSV |
| 实际更新耗时 | benchmark/latency_10000.json及10000个原始计时值 |
| 短客户端替代桥接 | evidence/short_client_test_receipt.json；仅此入口的有限验证，不证明旧原生启停路线修复 |

原始MAT和完整场结果已保存在本机本目录。轻量交付ZIP包含源码、配置、报告、日志、回执、CSV/JSON及工程文件，**不包含大型原始MAT和场结果缓存目录**；具体清单在ZIP内PACKAGE_MANIFEST.json。不能把轻量包中的工程文件单独存在当作场结果完整复制。

MATLAB仍使用`E:/matlab`原R2021b。ANSYS计算使用`E:/B_remaining_20261108_v1/em`英文路径；中文目录只作归档。要查看已恢复的工程，使用归档回执内的英文restore_project路径。

已有运行脚本拒绝覆盖既有结果、回执及偏好目录。若要重复控制试验，用`tools/make_clean_control_replay.py`指定一个不存在的新目录；它复制冻结数值源码与配置，仅给PowerShell包装器分配唯一英文偏好目录，不删除任何旧设置。已准备但未执行的干净副本见`evidence/fresh_control_replay_preparation.json`，先后运行其中两个PowerShell命令即可重放当前K_T的32任务；这些重放仍是已观察开发任务。

电磁与热模型是条件性模型。DW465_50来自本机ANSYS库；磁体、几何、绕组接法、比热、散热、非铜耗、工作制和120℃限值分别登记来源/假设。N38SHZ库条目不等同于原N38SH实物。新设计未通过完整导出门槛前，motor_model_export默认拒绝替换主控制对象；显式条件探索不改变主比较的M_f。

不要运行initialize_repair.py覆盖当前冻结配置；该脚本用于新目录初始化。当前配置、种子、控制源码和原始失败均应保留。任何继续改方法的工作须新协议版本，不能使用尚未运行的80组验证任务试调。
