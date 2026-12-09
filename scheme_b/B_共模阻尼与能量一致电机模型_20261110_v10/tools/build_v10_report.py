from common import *
import csv,numpy as np
for tag in ['close_scientific_audit','index_and_performance','original_preservation_v10','test_user_interface']:
 assert read(ROOT/'evidence'/(tag+'_process.json'))['actual_exit_code']==0,tag
control=read(ROOT/'reports/control_stage_aggregate.json');perf=read(ROOT/'reports/best_candidate_full_performance.json');runtime=read(ROOT/'reports/production_profile_selection.json');merged=read(ROOT/'reports/merged_backend_acceptance.json');energy=read(ROOT/'reports/energy_capability_audit.json');field=read(ROOT/'em/energy_holdout_receipt.json');thermal=read(ROOT/'reports/thermal_pareto_requirements.json');duty=read(ROOT/'reports/thermal_pareto_duty_verification.json');raw=read(ROOT/'reports/原始数值与工程_SHA256.json');best=control['best_nondegrading_development']
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat()
status=dict(status='V10_V11_FINITE_OPTIMIZATION_AND_VERIFICATION_COMPLETE_WITH_OPEN_GATES',updated_jst=stamp,all_targets_passed=False,
 control_candidates=18,changed_control_trajectories=1452,zero_regressions=4,unique_observed_control_tasks=96,new_independent_control_units=0,best_observed_control=best['variant'],best_observed_stress_gain_percent=best['stress_gain_percent'],best_observed_primary_gain_percent=best['primary_gain_percent'],five_percent_stress_gate_pass=False,controller_adopted=False,original_formal_stress_gain_percent=2.93810213086165,
 regular_B10_merged_fields_C_validated_cases=176,original_actor_unchanged=True,new_Gamma_and_domain_in_C_timed_period=True,full_period_confirmed_domain_exits=merged['full_period_domain_exits'],selected_window_domain_exits=merged['selected_window_domain_exits'],full_period_unknowns=merged['full_period_unknowns'],
 MATLAB_sessions_actual_exit=[0,0],MATLAB_C_full_productions=192,old_native_MATLAB_heap_repaired=False,
 regular_cycle_samples=runtime['regular_profile_samples'],regular_cycle_p99_ms=runtime['regular_p99_ms'],regular_cycle_max_ms=runtime['regular_max_ms'],regular_one_ms_test_pass=runtime['regular_one_ms_pass'],cached_timer_max_ms=runtime['cached_timer_max_ms'],cached_timer_adopted=False,cold_initialization_one_ms_pass=False,hardware_WCET=False,
 flux_new_FEA_points=4,flux_new_FEA_pass=energy['flux_validation_pass'],maximum_flux_relative_error=energy['maximum_flux_relative_error'],torque_failed_points=energy['torque_consistency_failed_points'],validated_torque_API_enabled=False,coenergy_minimum_Bernstein_eigenvalue_H=read(ROOT/'config/frozen_energy_map.json')['minimum_Bernstein_eigenvalue_H'],
 original_Mf_replaced=False,real_motor_rating_pass=False,real_thermal_rating_pass=False,fair_G4_motor_controller_complete=False,
 thermal_pareto_designs=thermal['designs'],thermal_nine_combinations_per_design=True,thermal_all_time_upper_C=max(r['all_time_comparison_upper_C'] for r in duty['conditions']),cooling_and_duty_measured=False,real_material_temperature_curves_available=False,
 raw_files=raw['unique_files'],raw_bytes=raw['bytes'],raw_workspace=str(WORK),original_G0_G1_frozen_hashes_unchanged=True)
write(ROOT/'OPTIMIZATION_STATUS_v10.json',status)
metric_labels={'tau_peak_Nm':'全任务支路峰值均值/N·m','angle_rmse_deg':'原始参考RMSE均值/(°)','completion_confirmed_s':'确认完成时间均值/s','tail_settled_confirmed_s':'尾稳确认时间均值/s','current_peak_A':'实际电流峰值均值/A','capacity_share_rms_Nm':'容量分担RMS均值/N·m','reverse_duration_s':'反向时长均值/s'}
tables=[]
for cohort in perf['cohorts']:
 tables += [f'### {"原观察应力" if cohort["cohort"]=="stress" else "原观察主组"}{cohort["tasks"]}任务','', '| 指标 | window_cost基线 | 保留的原执行器 | lead_f1000_p1开发候选 |','|---|---:|---:|---:|']
 for key,label in metric_labels.items():
  v=cohort['metrics'][key];tables.append(f'| {label} | {v["baseline_mean"]:.9f} | {v["retained_actor_mean"]:.9f} | {v["candidate_mean"]:.9f} |')
 tables += [f'| 完成/尾稳确认比例 | {cohort["tasks"]}/{cohort["tasks"]} | {cohort["tasks"]}/{cohort["tasks"]} | {cohort["candidate_completion"]}/{cohort["tasks"]} |','']
emtable=['| Id/A | Iq/A | 新点磁链误差/% | FEA转矩/N·m | 候选公式转矩/N·m | 转矩门槛 |','|---:|---:|---:|---:|---:|---|']
for p in field['points']:emtable.append(f'| {p["id_A"]} | {p["iq_A"]} | {100*p["flux_vector_relative_error"]:.6f} | {p["torque_FEA_Nm"]:.6f} | {p["torque_model_Nm"]:.6f} | {"通过" if p["torque_consistency_pass"] else "未通过"} |')
thtable=['| 铜占比 | Gw/(W/K) | Ga/(W/K) | 铜质量/kg | 最坏连续温度/℃ | 归一化热导成本代理 |','|---:|---:|---:|---:|---:|---:|']
for p in thermal['designs']:thtable.append(f'| {p["fill"]:.1f} | {p["Gw_W_K"]:.6f} | {p["Ga_W_K"]:.6f} | {p["copper_mass_kg"]:.6f} | {p["worst_C"]:.6f} | {p["nominal_proxy_cost"]:.6f} |')
text=f'''# 方案B续轮优化与验收记录（v10—v11）

更新：{stamp}。本轮执行了共模阻尼、因果负载前馈、完整C监测集成、磁共能磁链拟合与新Maxwell工况、连续热导需求优化。结果均属于原冻结假设M_f或条件电机模型；原数据和原正式控制结果保持冻结。

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Verification Status: 已列明计算与复核完成，未通过项保留
- Version Label: commonmode_v10_loadlead_v11_B10_electrical_coenergy

## 五项结果

| 项目 | 新结果 | 验收边界 |
|---|---|---|
| 控制 | 最好轨迹非退化开发候选应力重载降峰{best['stress_gain_percent']:.6f}%，原观察主组重载{best['primary_gain_percent']:.6f}% | 应力仍低于5%；未做新控制独立验证，未采用。正式应力仍2.938102% |
| 软件 | 常规B10在176旧任务上物理等价；两次MATLAB各96完整C生产与全信号读取均正常退出 | 原生MEX堆损坏未根治；首次前端引用路径错误另版修复并保留失败 |
| 时序 | 含窄区间与域标记的常规B10共144000周期，p99={runtime['regular_p99_ms']:.7f}ms，样本最大{runtime['regular_max_ms']:.7f}ms | 本机循环1ms试验通过；频率缓存候选最大{runtime['cached_timer_max_ms']:.7f}ms而拒绝；冷初始化和硬件WCET未通过/未验证 |
| 包络 | 已冻结γ窄区间进入C循环并与域标记一同在时间戳前消耗；176数据回放端点/域状态一致 | 全周期新发现60个确认域外周期；所选保持窗口仍域外0。没有把域外或未知变为已验证安全 |
| 电磁/热 | 共能势模型新4个FEA磁链工况全部通过，最大误差{100*energy['maximum_flux_relative_error']:.6f}%；热导成本代理下降且保留5℃假设裕量 | 转矩3/4点失败，转矩API禁用；实际温度曲线、冷却、工作制与真实额定仍缺 |

## 控制方法与完整结果

V10用名义转子输出侧惯量Jm、叶片惯量Jb和总刚度K构造名义共模频率wn=sqrt(K(1/Jm+1/Jb))，由现有电机/叶片速度差形成额外阻尼目标。ζ增量0.03/0.06/0.12，分别检验全激活/估计转矩过剩时激活，并使用原分配或固定的分担保护最小峰值分配，共12候选。所有校正都经过原总量、容量、斜率和名义指令冲量账户限幅；这不是全非线性稳定性定理。八个候选进入全部旧S16/V80，未达联合门槛。

V11保持原估计器，把已有未滤波负载估计与滤波值之差乘固定η=0.25/0.5/1，作为激活期间的总指令补偿，再受相同限幅。未新增真实转矩、真实参数或未来日程。恒定估计输入下该残差趋零；闭环还含激活和限幅，不能据此推称实际总冲量为零。六候选均进入旧96任务，最好为lead_f1000_p1。

总计18候选、1452条改变策略轨迹和4条零回归，仍只有96个唯一已观察任务。新控制校准/主验证/应力种子3396100/3396200/3396300未启用。18候选均未通过应力5%目标，未采用新执行器。候选轨迹检查不等于候选新独立时序验收。原主验证5.966037%和原应力2.938102%保持原冻结角色；不能把旧主80再叫新方法独立验证。

{chr(10).join(tables)}

重载降峰采用均值之比，S16中4个重载任务为4.228446%，V80中20个重载为6.871072%；表内全任务平均峰值使用不同集合。最好候选相对原执行器的主组RMSE略变差，相对应力基线window_cost的完成时间仍更长，不能声称所有性能同时改善。完成标记门槛检查是否丢失完成确认，不等同完成时间不增加。

所有新表只使用显式重算指标。每条轨迹的实际τ、Te、电流/电压、能量关系和原始参考误差由独立原始信号评价函数核对；完成/尾稳时间重新从轨迹确认。上一轮复制基线辅助列的做法未再用于本轮。

## C路径、域状态与时序

B10OUT01保留原外包络，新增calibrated_lower/upper和每周期10个domain_code。γ=1.1269175240250433及其余量/域系数保持原冻结值，原执行器不变。窄区间与域码在C内计算并进入周期结束前的volatile校验和；没有把它们留到MATLAB读取后才补算。176任务与旧物理结果相同，重算增加0个统计单位。

域码0表示已知特征在扩展观测域内，1表示确认域外，2表示值或域未知；1在聚合状态中优先于2。逐周期扫描发现60个确认域外周期，原选定保持窗口域外为0。初始一致性未知按未知保留。域内只是经验适用性标记，并非连续时间或物理安全证书。原窄区间新80任务19740节点行零遗漏的结论保留其原离散保持窗口范围，本轮回放不是第二批新统计验证。

现有MATLAB常规B10两次独立会话均完成96个C完整生产和全信号回读，192个C子进程和两次MATLAB都退出0。B10与B4格式显式区分；畸形输入不发布READY、不创建输出；已有输出被拒绝且保持SHA。首次前端生成器残留旧参考目录后缀，逻辑失败；v2新文件与新输出目录修正，失败证据保留。原MEX长批/短批堆损坏仍未根治。

常规B10在两项既定对照中合并144000周期，含全部24个新进程首周期，p99={runtime['regular_p99_ms']:.7f}ms、样本最大{runtime['regular_max_ms']:.7f}ms，所有样本保留。本机循环1ms门槛通过，IO、配置和缓冲分配在循环外，C初始化样本最大约{merged['cold_initialization_max_ms']:.6f}ms；原MATLAB冷模块初始化44.7366ms仍未改为1ms通过。没有硬件ADC/PWM或WCET结论。

额外试验只缓存性能计数器频率，全部计算和每QP诊断仍保留。该做法符合[Microsoft QueryPerformanceFrequency文档](https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancefrequency)的应用初始化缓存说明，但本机成对测试最大{runtime['cached_timer_max_ms']:.7f}ms（Q001第2456周期，0基），1ms未通过。数值176等价不能替代时序门槛，缓存版本不采用，未补跑可选MATLAB会话。当前证据不能证明变慢的根因；全部失败样本和配置保留。

## 电气磁共能势模型与新FEA验证

采用原17个Maxwell点，令归一化电流x=Id/80、y=Iq/80，拟合Ψ=80Σc_ab x^a y^b，并定义λ=∇_IΨ。拟合的dq共能变化为1.5Ψ，未知加常数未识别，不能作为完整电机绝对储能。开发最大磁链向量相对误差0.793312%、RMS0.366295%，三次模型已满足事前标准并冻结，没有在看到新FEA后回拟合。

模型增量电感为Ψ对电流的Hessian。九个Bernstein系数矩阵均正定，最小特征值0.0004692085H，对模型电流盒[-40,40]×[0,82]给出充分正定性判据；这不是全物理电机验证。旧q82和组合89A属于辨识样本，未扩大控制80A资源盘。局部(0,80)与同一开发资料的FD矩阵Frobenius差约2.754%，仅为校准诊断，不是新独立电感验证。

四个新电流点每点独立Maxwell项目，实际电流矢量28.28/63.25A，源几何88对象、72线圈边不变。求解、保存、关闭、重开、72线圈A积分重提取均通过，工程SHA未变。磁链四点均通过3%标准，但候选转矩公式4.5(λd Iq−λq Id)有三点不满足max(0.5N·m,5%FEA转矩)标准。

{chr(10).join(emtable)}

直接代入原生FEA磁链仍有三点公式失败，故提高电流-磁链拟合精度本身不能闭合转矩能力。转角/谐波或归一化等因素值得排查，尚未证明根因。Python与MATLAB公共转矩调用明确拒绝未验收能力；只提供受限磁链/模型增量矩阵。MATLAB与Python六点对照磁链差5.55e-17Wb、电感差8.67e-19H，未知能力和超80A资源请求被拒绝。

补算的仿射对称磁链模型同样只用原17点，其四点最大误差5.55%；该对照在看到新点后才定义，只作事后诊断，不冒称预注册对照。三次磁链模型原样冻结，实际转矩、转角、温度、损耗和真实额定验收仍未完成。原M_f参数没有替换，G4公平新旧电机/控制联合比较未完成。

## 连续热导需求与模型内全时间验证

对原四节点网络作Schur消元。Gw为绕组到定子热导，Ga为机壳对环境热导，R11/R12为定子-转子内部二节点阻抗矩阵元素。80A铜耗用Pcu=P0+κθw，θw为相对40℃环境的绕组温升。消元得到θw=(A_noncu+R_eff P0)/(1−κR_eff)，R_eff=1/(Ga·冷却倍率)+R11+1/Gw。115℃内部目标可转化为a/Ga+b/Gw≤c；对正热导这是凸约束。以Gw/18+Ga/12为归一化代理成本，边界候选与KKT残差核验给出模型内最低代理成本解。它不是已识别的价格或制造成本。

{chr(10).join(thtable)}

铜占比0.5时，Gw21.902731/Ga24的代理成本相对上轮27/24下降8.0909%；或保持Gw27，所需Ga降到21.996941，环境热导需求下降8.3461%。代价是最坏温度从原方案110.34℃升至115℃，仍留相对假设120℃界的5℃裕量。铜0.6方案多用20%铜，不能跨资源记为免费收益。

四设计各九个冷却/损耗组合，共36个10s通80A、50s断流、200rpm周期模型通过精确周期、能量、步长与独立图形式Radau复核。Aon为Metzler/Hurwitz，构造同时压住on/off向量场的共同上向量；模型内全部时间温度不超过115℃，不只是在离散温度点抽检。

该结论以具名恒定场损耗、Rs(T)反馈、假设环境/热导/工作制和假设温限成立为前提。没有Br(T)、Hc(T)、温度损耗、真实冷却/工作制/温限或温升测量，真实热/电磁额定仍未验收，80A之外不外推。

## 数据与后续边界

本轮{raw['unique_files']}个原始数值/工程文件、{raw['bytes']}字节已列SHA-256；实际保存在{WORK}，本目录results为显式目录链接。原G1的2352文件、10960108788字节及7项G0接受哈希最终只读复核通过。失败、未采用profile、原生工程和日志均保留。

任务/窗口/节点单位、伪重复、选择后验证、数据泄漏、缺失填零、比值口径、均值掩盖单任务伤害、选择性删失败、多候选挑结果、资源变更和概率/物理外推共11类统计误用均按本报告边界处理。没有把软件重算或模型正定性当实机能力验证。机器状态all_targets_passed仍为false。
'''
target=ROOT/'reports/续轮优化与验收记录_v10_20261110.md';assert not target.exists();target.write_text(text,encoding='utf-8')
(ROOT/'00_本轮从这里开始.md').write_text('''# 本轮结果入口

先读reports/续轮优化与验收记录_v10_20261110.md和OPTIMIZATION_STATUS_v10.json。科学计算与复核完成，控制应力5%仍未达到，未采用新控制器。

本轮生产默认是常规B10：新窄区间和10特征域状态在C循环中直接输出，两次MATLAB各96完整生产通过。频率缓存候选时序失败，cached目录只作历史。

磁共能磁链模型通过4个新FEA点，但转矩3点失败；energy_torque被明确拒绝。热导需求优化在假设模型内验证，不等于真实额定。

results指向E:/B_commonmode_energy_model_20261110_v10。原始数据仅做SHA索引，未重复复制到D盘。最终交付以交付校验_v10_20261110.json及实际打包退出回执为准。
''',encoding='utf-8')
(ROOT/'如何读取本轮数据.md').write_text('''# 当前MATLAB读取入口

```matlab
addpath('src');
[r,cfg,info]=load_v10_case('production','H001');
% r.calibrated_lower/upper已由C计算；r.outer_lower/upper是保留的旧外包络。
% r.domain_code为逐特征0域内/1确认域外/2未知；r.empirical_scope_code为聚合状态。
[d,~,m]=load_v10_case('lead_development','S003','lead_f1000_p1');
[lambda,L,scope]=energy_flux_model(-20,60);
```

生产字段新增已进C周期；不要将B4旧格式按B10读取。开发候选未通过正式目标，信息中校准区间适用标记为false。cached_history只提供已拒绝方案的数据回看。

只读磁链接口不提供已验收转矩；energy_torque明确报错。曲线限于源转角与条件材料，没有新参数回填原M_f。运行完整生产可调用run_merged_backend96_v2并选择新的run_id，它拒绝覆盖已有目录。

数据、系数、原生工程、源快照、失败记录和实际退出码全部保留。待完成真实额定和新控制独立验证的边界见总报告。
''',encoding='utf-8')
(BASE/'最新五项优化结果_20261110_v10.md').write_text(f'# 当前续轮结果\n\n目录：{ROOT}\n\n从00_本轮从这里开始.md阅读。控制5%未过，缓存时序候选被拒绝，磁链通过而转矩3点失败；真实额定/原生heap/冷启动仍开放。旧v6/G0/G1保持冻结。\n',encoding='utf-8')
print('V10_REPORT_AND_STATUS_CREATED',flush=True)
