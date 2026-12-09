from pathlib import Path
import csv,json,math,statistics,hashlib,shutil,sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT=Path("D:/三电机设计与实际支路峰值约束/week2_20261025_v1")
REPORT=ROOT/"reports"; EVID=ROOT/"evidence"
def read(rel):
    with (ROOT/rel).open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def load(rel):return json.loads((ROOT/rel).read_text(encoding="utf-8-sig"))
def val(r,k):return float(r[k])
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
rows=read("results/closed_loop_v1/all_metrics.csv")
assert len(rows)==40 and len({(r["case_id"],r["variant"]) for r in rows})==40
protocol=load("config/protocol.json")
variants=protocol["variants"];cases=protocol["case_ids"]
assert set((r["case_id"],r["variant"]) for r in rows)==set((c,v) for c in cases for v in variants)
summaries={}
for v in variants:
    a=[r for r in rows if r["variant"]==v];assert len(a)==8
    summaries[v]={"n":8,"mean_tau_peak_Nm":statistics.mean(val(r,"tau_peak_Nm") for r in a),
     "mean_raw_angle_rmse_deg":statistics.mean(val(r,"angle_rmse_deg") for r in a),
     "mean_share_rms_Nm":statistics.mean(val(r,"capacity_share_rms_Nm") for r in a),
     "output_infeasible_steps":sum(int(r["output_infeasible_steps"]) for r in a),
     "legacy_failure_count":sum(int(r["legacy_software_failure"]) for r in a),
     "diagnostic_band_entry_observed":sum(int(r["completion_observed"]) for r in a)}
feas=read("results/prediction_diagnostics_v1/snapshot_feasibility.csv")
errors=read("results/prediction_diagnostics_v1/prediction_error_channels.csv")
assert len(feas)==108 and len(errors)==1260
diag=read("results/postprocess_v1/control_feasibility_diagnostics.csv")
common=read("results/postprocess_v1/common_limit_metrics.csv")
assert len(common)==120 and len(diag)==24
contrast=read("results/postprocess_v1/difference_from_window.csv")
feas_summary={}
for L in protocol["limits_Nm"]:
    a=[r for r in feas if val(r,"limit_Nm")==L]
    assert len(a)==36 and all(r["phase1_status"]=="linprog_phase1" for r in a)
    feas_summary[str(L)]={"snapshots":36,"feasible":sum(int(r["feasible"]) for r in a),
       "max_minimum_uniform_slack_Nm":max(val(r,"minimum_uniform_nominal_slack_Nm") for r in a)}
errors30={}
for mode in sorted({r["diagnostic"] for r in errors}):
    a=[r for r in errors if r["diagnostic"]==mode and math.isclose(val(r,"node_s"),.03)]
    errors30[mode]={"snapshots":len(a),"mean_branch_RMS_Nm":statistics.mean(val(r,"rms_branch_error_Nm") for r in a),
                   "max_abs_error_Nm":max(val(r,"max_abs_branch_error_Nm") for r in a)}
structure={}
for v in variants[2:]:
    a=[r for r in diag if r["variant"]==v];b=[r for r in contrast if r["variant"]==v]
    structure[v]={"control_updates":48000,"output_infeasible_steps":sum(int(r["output_infeasible_steps"]) for r in a),
      "sum_necessary_condition_violations":sum(int(r["sum_necessary_condition_violations"]) for r in a),
      "actual_next_violation_given_nominal_feasible":sum(int(r["next_actual_violation_when_nominal_feasible_steps"]) for r in a),
      "max_nominal_violation_on_feasible_steps_Nm":max(val(r,"max_nominal_violation_on_feasible_steps_Nm") for r in a),
      "max_command_difference_vs_window_Nm":max(val(r,"max_command_difference_from_window_Nm") for r in b)}
regress=[]
for p in sorted((ROOT/"results/closed_loop_v1").glob("*_DONE.json")):
    a=json.loads(p.read_text(encoding="utf-8"))
    if a["regression"]["applicable"]:regress.append(a["regression"])
assert len(regress)==6 and all(r["passed"] for r in regress)
units=load("results/unit_attempt01/report.json")
prediction=load("results/prediction_diagnostics_v1/report.json")
contract=load("results/parameter_contract_v1/report.json")
assert units["all_passed"] and prediction["checks_passed"] and contract["all_passed"]
checks_count=units["checks"]+prediction["checks"]+contract["checks"]
maxreg={key:max(r[key] for r in regress) for key in ["max_state_difference","max_tau_difference_Nm","max_input_voltage_difference_V"]}
summary={"status":"COMPLETED_MF_WEEK2","implementation_checks":checks_count,"frozen_full_trajectory_regressions":6,
 "regression_max_errors":maxreg,"development_tasks":8,"closed_loop_trajectories":40,
 "counterfactual_snapshots":36,"counterfactual_windows":108,"snapshot_feasibility_rows":108,
 "common_limit_evaluation_rows":120,"variants":summaries,"snapshot_feasibility":feas_summary,
 "prediction_30ms":errors30,"structural_diagnostics":structure,
 "no_independent_confirmation":True,"no_new_motor_design":True,
 "no_robust_output_guarantee":True,"maxwell_status":"Desktop startup succeeds; Maxwell 2D design creation and diagnostic message read fail; field extraction not completed."}
dump(ROOT/"results/week2_summary.json",summary)
names={"terminal_frozen":"原终点分配","window_cost":"窗口代价","peak_nom_60k":"名义限值60 kN·m","peak_nom_80k":"名义限值80 kN·m","peak_nom_100k":"名义限值100 kN·m"}
table="\n".join(f"|{names[v]}|{summaries[v]['mean_tau_peak_Nm']/1000:.6f}|{summaries[v]['mean_raw_angle_rmse_deg']:.8f}|{summaries[v]['mean_share_rms_Nm']:.3f}|{summaries[v]['output_infeasible_steps']}|" for v in variants)
ftable="\n".join(f"|{int(int(L)/1000)}|{s['feasible']}/36|{s['max_minimum_uniform_slack_Nm']/1000:.4f}|" for L,s in feas_summary.items())
errnames={"deployable_vs_frozen_hold":"测量/估计输入，对恒输入恒外部条件",
"tau_oracle_only":"仅替换真实转矩（离线）","load_oracle_only":"仅替换真实负载（离线）",
"tau_and_load_oracle":"同时替换转矩与负载（离线）","nominal_fullstate_model_reduction":"名义参数、完整状态：11状态缩减对14状态PI对象",
"future_external_change":"保持U下，未来外部变化的对照差",
"future_replanning":"相同外部条件下，滚动重规划与保持U的对照差"}
etable="\n".join(f"|{errnames[k]}|{s['mean_branch_RMS_Nm']:.3f}|{s['max_abs_error_Nm']:.3f}|" for k,s in errors30.items())
rtable="\n".join(f"|{names[v]}|{s['output_infeasible_steps']}|{s['sum_necessary_condition_violations']}|{s['actual_next_violation_given_nominal_feasible']}|" for v,s in structure.items())
mean_window=summaries["window_cost"]["mean_tau_peak_Nm"];mean_terminal=summaries["terminal_frozen"]["mean_tau_peak_Nm"]
pct=(mean_window/mean_terminal-1)*100
improvement=mean_window-summaries["peak_nom_60k"]["mean_tau_peak_Nm"]
report=f"""**B方案第二周：M_f多节点预测、名义峰值约束与可行性验证**

日期：2026-10-25。版本B_week2_v1。输出根目录为D:/三电机设计与实际支路峰值约束/week2_20261025_v1。

**本周M_f算法主线已完成实现和开发验证，但当前名义约束原型未取得5%的实际降峰收益。** 40条闭环轨迹全部完成，严格限值下的不可行、回退和实际越界均保留。Maxwell只能确认独立无界面会话启动成功，二维设计创建接口仍失败，未完成场参数提取；新电机几何与额定路线也未冻结。

**Material Passport**

Origin Skill：academic-research-suite实验实施/验证指导。Implementation：新MATLAB原型已运行。Verification：{checks_count}项实现/记录检查、6条完整旧轨迹回归通过；性能证据为开发性、不具独立确认性质。对象、随机范围仍为研究假设；没有真实机械安全、硬实时或工程容错结论。

**1．交付范围与实际实现**

|任务|结果|
|---|---|
|多节点预测|1/5/10/20/30 ms，相对每个控制时刻；缓存11状态名义映射|
|30 ms回归|状态/输入/负载映射与原predictor一致，原预测输出记录一致|
|独立数值核对|ODE传播、120组一般QP与quadprog对照、置换和全能力零等检查|
|参数/惯量接口|Kt—磁链、转子惯量—共同惯量/预测器、Rs—电流积分增益等7项检查|
|保持输入诊断|36个旧状态快照，108个反事实短窗，1260条误差通道记录|
|输出不等式|三个指令变量、总和等式、幅值/变化率及30条节点输出不等式|
|名义可行性|108个快照/限值组合，几何求解与linprog阶段一松弛诊断|
|闭环比较|8个开发任务×5方法，共40条6 s轨迹；全部原始MAT、指标和日志留存|
|共同限值评价|所有方法统一按60/80/100 kN·m重新评价，120行，避免各自限值自评分|
|Maxwell|启动成功，创建Maxwell 2D设计及消息读取失败；无场求解/参数提取|
|第三周内容|鲁棒裕度、完整两阶段恢复和新增总量治理尚未实现，不算本周成果|

第一周15个文件字节一致，峰值摘要仅生成时间变化，已登记并保留，未回滚该更新。源码在matlab/+bweek2，历史源代码只读副本在vendor/source。本周使用独立输出目录，没有重跑完整N200。

**2．预先固定的开发协议**

数值限值L_tau_numeric_w2_v1为60、80、100 kN·m，各支路相同；它们是本轮新方法运行前声明的整数量级数值试验输入，用于检查不同可行状态，不来源于机械许用值或确认集分位数。预测误差与节点间裕度均为0，本周只检验名义原型。

6个原任务来自test_001、002、003、004、046、047；另2个任务由001/003平移参考、负载和容量事件生成。物理参数和噪声沿用，因此8个任务不是8份独立随机样本。所有方法在同一任务共享全部条件，未知真实事件没有进入控制器。

方法为原终点分配、节点均匀平均的窗口代价、同一窗口目标加三档名义输出界。共同环和原权重保持冻结，没有调参；本次不等于最终等预算整定后的方法优劣确认。

基本指令集合和总和不变。名义输出约束交集为空时，预先规定回退至相同窗口代价分配，并标记output_infeasible/output_fallback；回退只保证原指令约束，不能保证新增输出界。没有把这种不可行标成求解器成功满足了全部约束。

**3．实现与旧轨迹回归**

{checks_count}项检查包括526项映射/求解/信息结构检查、72项快照预测与电流积分状态回读、7项名义参数契约检查。120组QP包含已构造的可行、不可行和退化问题，参考求解器为本机优化工具箱quadprog。测试是软件/名义模型检查，不是工程安全验证。

6条终点基线整段状态、τ和输入电压与对应冻结轨迹回归，最大差分别为：
- 状态：{maxreg['max_state_difference']:.6g}；
- 实际支路转矩：{maxreg['max_tau_difference_Nm']:.6g} N·m；
- 输入电压：{maxreg['max_input_voltage_difference_V']:.6g} V。

新控制器接口仅含测量、原始参考、收到的能力、固定名义参数和自身状态。真参数/实际τ/真实事件用于对象与离线诊断。积分器状态的离线重建只服务短窗反事实，不输入可部署控制器。

**4．保持输入预测结果**

对36个预先列出的旧状态，分别做真实对象保持U且冻结外部条件、保持U但沿用原外部变化、名义完整状态物理对象等短窗。下表为30 ms节点，先对三支路取RMS，再对36快照取均值；最后一列是快照/支路绝对误差最大值。

|诊断|平均快照支路RMS/N·m|最大绝对值/N·m|
|---|---:|---:|
{etable}

替换真实转矩/负载只用于离线oracle对照，没有实现真值反馈控制。各行是不同条件下的匹配对照，不是可相加的误差贡献或方差分解。名义完整状态行的较小误差不能直接量化“真实系统多少误差来自某个模块”。

本结果说明，30 ms映射回归正确与实际预测误差小是两回事。尤其早期节点仍带着重构误差；增加节点数量本身不提供真实输出保证。

![预测输入替换诊断](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/figures/prediction_oracle_contrasts.png>)

**5．名义可行性与固定总量的限制**

|数值限值/kN·m|36个旧快照中名义可行|最大最小统一松弛/kN·m|
|---:|---:|---:|
{ftable}

快照比例不代表整段轨迹的可行率。闭环中每个限值方法共48000个控制更新，得到：

|方法|输出交集不可行更新|违反总量必要条件的更新|名义可行但下一实际状态越界的更新|
|---|---:|---:|---:|
{rtable}

后三列有重叠含义，不能相加或当独立试验样本。名义可行时返回解的名义输出残差为0（按保存结果）；实际下一状态仍可越界，说明零裕度名义约束不保证真实14状态对象输出。补充幅值检查表明这些计数不是仅有浮点级跨界，详见feasible_excess_magnitudes.csv。

对本周三支路对称的名义预测器，已核查每个节点1ᵀBτ的三个元素相同。当1ᵀU固定时，该节点预测总传递转矩由自由响应与固定总量决定，重分配不能改变它。如果其绝对值超过3L，则任何分配都不可能让三个支路同时满足绝对值不超过L。

60 kN·m下有541次可由此必要条件直接排除；80 kN·m下该条件未触发，却仍出现233次交集为空，说明还需检查逐支路界、变化率、初态和多节点的联合限制。本周没有进一步将这些原因强行百分比分摊。该结构结论限于名义对称预测模型，不是实际失配非线性系统的全局定理。

**6．40条开发轨迹的实际结果**

各行按相同8任务平均；没有新的置信区间或显著性主张。

|方法|平均实际支路峰值/kN·m|平均原始参考RMSE/°|平均比例RMS/N·m|名义输出不可行更新|
|---|---:|---:|---:|---:|
{table}

窗口代价相对原终点分配平均峰值变化为{pct:+.5f}%。80/100 kN·m版本的整段指令与窗口版本完全相同；60 kN·m版本有指令变化，但相对窗口版本的平均峰值仅降低{improvement:.3f} N·m。**本原型没有达到约5%的降峰继续门槛，也不能宣布新峰值控制有效。**

所有40条均通过旧软件阈值并在预设诊断入带规则下观察到一次持续0.2 s入带；这不表示新研究输出界满足。入带规则是参考结束后首次满足角误差与速度带，不排除后续扰动再次离带，不能替代最终工程任务完成规格。

同一数值限值下的真实超限必须使用common_limit_metrics.csv比较。基线没有施加新增限值，其原指标中的无界值/0不能与有限限值控制器直接比“超限更少”。

![开发任务峰值比较](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/figures/actual_peak_comparison.png>)

![R003不可行与实际越界](<D:/三电机设计与实际支路峰值约束/week2_20261025_v1/reports/figures/R003_infeasibility.png>)

**7．未完成项与下一阶段**

本周完成M_f上的名义原型和可行性证据；没有完成鲁棒误差界、连续窗口约束、递归可行性、全局稳定、新电机几何或正式确认。

下一阶段优先研究不可行时的处理：完整松弛恢复、是否需要改变共同总请求、如何保留原始任务要求，以及可校准的绝对输出误差裕度。先在本周保存的失败快照上证明新机制真正改变决策与输出，再考虑扩大调参或样本量。若只能靠明显降速获得低峰值，应报告折中或缩小主张。

Maxwell探测已使用独立无界面会话，GetVersion成功，但正确类型的二维设计创建仍报接口调用失败，消息读取也失败；未确定是许可、接口还是运行环境原因。独立会话已关闭，未触碰用户已有工程。没有完成等值参数提取；这项并行条件需另行处理，不阻塞已完成的M_f结果。

**8．计时与异常记录**

本轮部分MATLAB诊断与闭环任务并行，且完整控制函数包括多节点诊断记录，所以记录耗时仅作开发成本，不能作严肃的求解器速度排名或1 ms硬实时证明。

MATLAB多次在结果完成后的退出阶段报告Settings无法识别，日志完整保留；判定依据为输出检查和任务回执，不称无警告运行。初版续跑汇总误把首批5行的all_metrics.csv再次纳入，导致45行；已改为只读40个任务指标文件，按case_id/variant唯一键验证，并保留all_metrics_before_dedup.csv。所有表和图使用修正后的40行，轨迹没有重跑。

本周代码、协议、配置、原始MAT、图件、全部失败/回退与数据核对均在本目录。第一周摘要的生成时间更新另见evidence/week1_concurrent_changes.json；其余内容经还原时间戳后的哈希核对一致。
"""
(REPORT/"03_第二周数值结果与边界.md").write_text(report,encoding="utf-8")
protocol_note="""**第二周算法与试验协议**

本周为M_f上的名义多节点原型，配置在config/protocol.json。研究限值60/80/100 kN·m、节点1/5/10/20/30 ms、零误差/网格裕度、固定共同环与分配权重，均在新方法结果前声明。没有重新整定，没有选择额定路线，没有读取未来真实事件作为控制输入。

已实现predictor_nodes、predict_nodes、assemble_output_constraints、check_output_feasibility、window_objective、allocate_window和通用三变量凸多面体QP求解。求解采用总和等式消元、二维多边形裁剪、内部/边界最小点检查；这是标准结构化实现，不作为本项目新增创新。

nominal peak问题不可行时，诊断原型返回同一窗口代价在原基本集合上的解，并明确记录输出不可行/回退。它不是第三周的两阶段松弛恢复，也不保证新增输出约束。基本指令可行与实际输出满足分别评价。

执行的8个任务、物理配置和5种方法完整保存在results/closed_loop_v1/jobs.mat，40个逐任务MAT分别包含r、row、regression。source_indices与时间平移在协议中列明。6个原任务和2个平移任务是开发集，不能当独立确认总体。

原始参考与治理后的参考分别保留；true plant参数只进对象，控制器用cfg.controller的固定名义信息。短窗oracle替换仅用于离线诊断。

后续复现应复制matlab、vendor、config至新目录，使用新的results；不要删除或覆盖当前结果。仅需补跑中断任务时，run_closed_loop会跳过DONE与FAILED任务；失败任务需检查原因后另起版本，不能自动改参数重试。
"""
(REPORT/"02_算法与冻结试验协议.md").write_text(protocol_note,encoding="utf-8")
nextweek="""**第三周接续清单**

先读03_第二周数值结果与边界.md及results/week2_summary.json。当前v1保留为负结果基线，勿为了得到正结果覆盖协议或删除不可行样本。

1. 在本周保存的不可行快照上实现两阶段恢复：先最小化明确的输出松弛，再在同一松弛水平优化协调。区分名义不可行、初态已超界和求解异常。
2. 对541次总量必要条件触发的情形，研究总请求治理或可行总和区间。重分配不能改变固定总量下的名义总输出；需要同时记录原始任务误差与完成代价。
3. 针对80 kN·m下仍有233次不可行、以及名义可行时实际越界，逐项诊断变化率、节点时域、初态重构和绝对预测误差。不要只加一个统一常数就称鲁棒。
4. 误差集合用开发/校准与新验证分离。旧快照和本周8任务均已观察，不再作独立确认；oracle结果不能计入可部署控制收益。
5. 先在少量机制例证明新策略改变了指令并改善真实输出，再做等预算整定、原始参考/资源匹配与新的配对试点。完整研究仍需独立确认样本量设计。
6. 额定路线、匝数/电流/磁链口径、任务规格及机械限值来源保持待定。允许命名研究假设继续M_f研究，不把数值限值变成机械安全界。
7. Maxwell仅确认Desktop启动，二维设计创建接口探测失败；场参数提取未完成。可另行诊断许可与运行环境，不宣称已建立M_ref/M_new。

本周没有证明B路线普遍无效，也没有证明其有效；实际结论是固定权重、零裕度、当前不可行回退的v1没有取得所需降峰收益。
"""
(REPORT/"04_第三周接续清单.md").write_text(nextweek,encoding="utf-8")
# Preserve review as historical evidence inside requested delivery folder.
review_src=Path("E:/ChatGPT/第二论文/b_week1_review_20261024")
review_dest=EVID/"week1_review_snapshot"
if not review_dest.exists():shutil.copytree(review_src,review_dest)
hist=(review_src/"B第一周查阅与第二周接续意见.md").read_text(encoding="utf-8")
hist=hist.replace("E:/ChatGPT/第二论文/b_week1_review_20261024/","D:/三电机设计与实际支路峰值约束/week2_20261025_v1/evidence/week1_review_snapshot/")
(REPORT/"01_第一周更正与接续.md").write_text("**历史查阅归档：以下为2026-10-24的第一周更正说明；第二周实施结果另见03。**\n\n"+hist,encoding="utf-8")
readme=f"""**B方案第二周交付索引**

日期：2026-10-25。M_f主线实现与开发验证已完成；当前名义约束原型未达到降峰目标。Maxwell场参数提取尚未完成。

|交付|状态|
|---|---|
|多节点预测、输出不等式、可行性及名义原型|已实现|
|实现/记录检查|{checks_count}项通过，另有6条完整旧轨迹回归通过|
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
"""
(ROOT/"README_第二周交付索引.md").write_text(readme,encoding="utf-8")
print(json.dumps({"status":"REPORTS_CREATED","checks":checks_count,"trajectories":40,"regressions":6,"mean_peak_change_window_vs_terminal_pct":pct,"mean_peak_reduction_60k_vs_window_Nm":improvement},ensure_ascii=False))

