from common import *
import csv,math
from scipy.io import loadmat
required=['control_table_raw_audit_v2','api_and_interval_domain_audit','test_user_reader_v2','original_preservation_v6','paired_timing_v1','robust_thermal_v1','br_independent_projects_v3','index_C_raw_data_v1']
for tag in required:assert read(ROOT/'evidence'/(tag+'_process.json'))['actual_exit_code']==0,tag
control=read(ROOT/'reports/control_table_audit_and_performance.json');interval=read(ROOT/'reports/interval80_acceptance.json');domain=read(ROOT/'reports/interval80_feature_domain_audit.json');timing=read(ROOT/'reports/paired_timing_acceptance.json');thermal=read(ROOT/'reports/robust_thermal_design.json');api=read(ROOT/'reports/matlab_C_api_acceptance.json');field=read(ROOT/'em/br_independent_v3_receipt.json')
assert field['status']=='PASS_THREE_INDEPENDENT_NATIVE_PROJECTS_SOLVED_CLOSED_REOPENED'
assert len(field['points'])==3 and field['original_source_unchanged']
best=control['best_noninferior_candidate'];I=interval['summaries'][-1];T=thermal['selected'];stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat()
status=dict(status='FINITE_FIVE_ITEM_OPTIMIZATION_COMPLETED_WITH_OPEN_GATES',updated_jst=stamp,
 all_defects_closed=False,controller_adopted=False,controller_candidate_policies=30,changed_control_trajectories=1620,zero_gain_regressions=4,unique_observed_control_tasks=96,new_independent_control_units=0,
 original_formal_stress_reduction_percent=2.93810213086165,original_formal_primary_heavy_reduction_percent=5.966036506689432,
 best_observed_development_candidate_passing_all_other_gates=best,stress_at_least5_pass=False,
 absolute_best_observed_stress_reduction_percent=4.693068982992377,absolute_best_has_secondary_gate_failures=True,
 MATLAB_C_API_two_complete_sessions_pass=True,MATLAB_C_child_productions=192,old_native_MATLAB_heap_defect_resolved=False,
 paired_C_timing=timing['summaries'],timing_all24_first_periods_included=True,hardware_WCET=False,MATLAB_cold_initialization_1ms_pass=False,
 interval80_acceptance=I,interval80_held_windows=domain['windows'],interval80_confirmed_domain_exit_windows=domain['confirmed_outside_windows'],interval80_unknown_windows=domain['unknown_windows'],
 new_calibrated_bounds_are_passive_monitoring=True,new_bounds_MATLAB_formula_test_pass=True,new_bounds_in_C_binary_replacing_old_hull=False,
 conditional_robust_thermal_design=T,real_cooling_duty_limits_or_material_temperature_identified=False,real_thermal_rating_pass=False,
 independent_Maxwell_static_projects=3,all3_solved_closed_reopened=True,Br_temperature_mapping_known=False,real_electromagnetic_rating_pass=False,fair_motor_controller_G4_pass=False,
 control_table_stale_auxiliary_fields_fixed=True,corrected_completion_time_cells=control['corrected_stale_completion_time_cells'],old_control_gate_decisions_unchanged=True,
 original_G0_G1_inventory_unchanged=True,raw_workspace=str(WORK),raw_visible_junction=str(ROOT/'results'))
write(ROOT/'OPTIMIZATION_STATUS_v6.json',status)
baseline={};current={}
for group in ['stress','validation']:
 rows=list(csv.DictReader((G1/'results'/group/'summary.csv').open(encoding='utf-8-sig')))
 baseline[group]=[r for r in rows if r['variant']=='window_cost'];current[group]=[r for r in rows if r['variant']=='blade_handoff']
def avg(rows,key):return sum(float(r[key]) for r in rows)/len(rows)
full=[]
names={'tau_peak_Nm':'全任务支路峰值均值/N·m','angle_rmse_deg':'原始参考角度RMSE均值/(°)','completion_confirmed_s':'确认完成时间均值/s','tail_settled_confirmed_s':'尾稳确认时间均值/s','current_peak_A':'实际电流峰值均值/A','capacity_share_rms_Nm':'容量分担RMS均值/N·m','reverse_duration_s':'反向时长均值/s'}
for cohort in control['best_noninferior_performance']:
 group='stress' if cohort['cohort']=='stress' else 'validation';count=cohort['tasks']
 full.extend([f'### {"原观察应力" if group=="stress" else "原观察主组"}{count}任务', '', '| 指标 | 原基线window_cost | 仍保留的原blade_handoff | 开发候选share_e05_g75 |','|---|---:|---:|---:|'])
 for key,label in names.items():full.append(f'| {label} | {avg(baseline[group],key):.9f} | {avg(current[group],key):.9f} | {cohort["metrics"][key]["candidate_mean"]:.9f} |')
 full.append(f'| 完成/尾稳确认比例 | {count}/{count} | {count}/{count} | {cohort["candidate_completion_count"]}/{count} |');full.append('')
fieldtable=['| 剩磁乘数（假设） | 静态转矩/N·m | 重开差值/N·m | 原生工程 |','|---:|---:|---:|---|']
for p in field['points']:fieldtable.append(f'| {p["Br_multiplier"]:.2f} | {p["torque_Nm"]:.9f} | {p["readback_difference_Nm"]:.3g} | {p["project"]} |')
text=f'''# 方案B五项优化与独立核验报告

更新：{stamp}。本轮程序、数据和工程位于 `{ROOT}`；大体量原始二进制位于 `{WORK}`，本目录results为显式目录链接。原v4/G0/G1冻结材料未覆盖。

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Verification Status: 已列明计算与复核范围通过；应力5%、原生堆损坏、冷启动和真实额定保持开放
- Version Label: five_item_v6_with_closed_v7_v8_v9_development

## 本轮五项结果

| 项目 | 本轮实际结果 | 未关闭边界 |
|---|---|---|
| 控制 | 30候选、1620条改变策略轨迹及4条零回归；既定其他门槛均通过的最好开发候选应力重载降峰{best['stress_reduction_percent']:.6f}% | 未达5%，未采用；原正式应力仍2.938102%。单纯最大4.693069%的候选有电流/分担副作用 |
| 软件 | 现有MATLAB两次独立会话各96任务完整C重算＋全信号回读＋物理恒等核对；192个C子进程及两个MATLAB均正常退出 | 证明新声明路线可用；原长批/短批MEX堆损坏未定位为已修复 |
| 1ms | 24次交替新进程、144000周期；fast p99={timing['summaries']['fast']['p99_ms']:.7f}ms，最大{timing['summaries']['fast']['maximum_ms']:.7f}ms | 对照最大{timing['summaries']['baseline']['maximum_ms']:.7f}ms，新最大更差；两者均通过。MATLAB冷初始化44.7366ms及硬件WCET未关闭 |
| 区间 | 新80任务、3948保持指令窗口、19740节点行零遗漏；宽度减少{I['width_reduction_percent']:.6f}%，点RMS减少{I['point_RMS_reduction_percent']:.6f}% | 有限离散节点经验，初始一致性未知80窗口；不构成连续时间、概率或执行硬约束证明 |
| 电磁/热 | 三个独立材料状态Maxwell工程均求解、关闭、重开复核；18热设计×9不确定组合，最优已测设计最坏{T['worst_continuous_C']:.6f}℃ | 热导需求增加；Br(T)/退磁/真实冷却与工作制、材料温限及温升实测仍缺；真实G2/G3/G4未关闭 |

## 控制算法与筛选

V6保持原总转矩指令，只优化三支路分配。决策量U为反映到输出侧的电磁转矩指令，不是真实支路轴转矩τ。固定总和与原接收容量、斜率限幅，将三维U降为两个自由变量；对原五个未来节点全部15个支路预测值的绝对值作最小最大优化。22次二分与凸多边形裁剪保留全部约束。200个独立SciPy HiGHS线性规划对照最大峰值差0.05493N·m，资源残差检查通过。

V7对名义容量分担RMS加二次子水平保护，限制向最小峰值解插值的幅度；对照分配在当前候选测量和内部状态上同步计算，不使用离线基线轨迹。200个独立Brent标量求根对照通过。V8测试60000/65000/70000N·m当前观测转矩触发，V9固定测试公共环带宽0.8/1/1.2倍与相对速度权重2/4/8倍。V9九个候选均在六任务筛查拒绝，未扩展。所有协议均在对应候选输出前保存。

V6四个候选、V7六个候选、V8五个候选进入全部原观察S16/V80。V6最高4.693069%伴主组电流/容量分担失败；V7通过其他既定门槛的最好应力结果3.836598%；V8最高3.999084%伴主组容量分担失败。V9中代表任务超过5%的权重仍有分担、误差或反向速度失败，没有升级为正式验证。

30候选只涉及96个唯一已观察任务。1624次执行不是1624个独立样本；新H/Z80任务未用于控制开发。没有启用新控制校准/独立验证种子3396100/3396200/3396300。未采用新控制器，原主80重载5.9660365%、原应力重载2.9381021%保持原冻结含义。有限候选失败不证明不存在满足目标的控制器。线性规划、区间缩放和权重筛查不作为新发明声明。

## 全面性能：不能只看降峰

以下是原观察任务中的开发描述，不能写成新候选独立验证。原基线、原执行器与最好保留其他既定门槛的开发候选均列出，避免把原有收益记成新增收益。

{chr(10).join(full)}
5%主指标用各正式重载子集的“均值之比”：应力4任务为2.938102%→3.836598%，主组20任务为5.966037%→6.660119%。上表全任务峰值均值不是该重载指标。既定完成门槛检查确认不丢失，并未约束完成时间不能增加；应力组候选相对window_cost的平均确认完成时间增加约0.134406s。因此不能声称全面性能同时改善。

## 原型汇总缺陷与数据权威版本

本轮原型表复制基线整行后仅更新明确复算指标，造成部分完成时间、辅助计数和时序列留有基线值。已从全部1624条二进制重新复核τ、角度RMSE、电流、分担、反向、超限和完成标记，纠正1415个完成/尾稳时间单元格，最大差0.7518s。原门槛所用指标逐项一致，全部原拒绝结论保持不变。

正式使用 `reports/audited_control_metrics_v2.csv`、`control_table_audit_and_performance.json`；旧宽表保留为历史，其未明确重算的辅助列无效。时序只使用独立时序报告。输入导出器单行容量表interp1错误、无settings句柄的退出错误和异构JSON读取器错误也均保留失败记录并另版修复；用户读取器v2实际MATLAB退出0，200个H001节点行端点对照最大差0，未知context被拒绝，未给改变控制器静默套用原执行器区间。

## 软件与计时的验收范围

新生产入口 `src/run_c_backend96.m` 由现有MATLAB启动外部C仿真，再完整回读、校核物理关系。两次独立会话各96任务、合计1152000次外环/11520000次PI，所有子进程退出0，MATLAB干净退出，完整主信号与预先校核的C后端一致。此证据不把原MEX长批/4任务短批改标为通过。旧崩溃栈的Add-On/HTTP/libxml2仅为线索，尚非已证明根因；没有改写安装文件或授权。未采用旧Windows版本不支持的-nojvm选项，参见[MathWorks启动选项说明](https://www.mathworks.com/help/matlab/matlab_env/startup-options.html)。

fast_monitor复用执行器已计算的传播量，再加互补观测的三维高频修正；策略不变，96任务物理信号完全一致，预测与原保守外包络差小于1e-4N·m。按每任务baseline/fast/fast/baseline交替，六任务共24新进程，各实现72000周期，全部首周期及所有异常耗时保留。p99由{timing['summaries']['baseline']['p99_ms']:.7f}→{timing['summaries']['fast']['p99_ms']:.7f}ms，仅小幅降低；最大值{timing['summaries']['baseline']['maximum_ms']:.7f}→{timing['summaries']['fast']['maximum_ms']:.7f}ms恶化。两者均满足本机1ms测试，不能宣称最大耗时改善。

计时包括控制、点预测、原外包络、十次PI及物理限幅、14状态RK4与写入前保护校验和；参考当前值预载，轨迹生成、分配和文件IO在周期外。新窄区间通过独立MATLAB公式接口提供，未冒充C二进制内已替换的外包络；没有将MATLAB第一次JIT/模块初始化44.7366ms改称1ms通过。这些是Windows实测，不是硬件WCET。

## 新80任务的区间与点预测

权重η=1点预测保持冻结。对旧W40/T16/R24/Q16共96个已观察任务，用全部窗口/支路/节点的绝对归一化残差最大值乘固定1.02，得到γ=1.1269175240250433，再冻结后生成新H64/Z16任务。γ是经验膨胀系数，区间为“当前点预测±γ×原紧区间对应context/节点余量”，没有用新80结果回调。

新80全部完成且尾稳，物理失败0；3948窗口、19740节点行零遗漏。平均全宽{I['legacy_full_width_Nm']:.6f}→{I['new_full_width_Nm']:.6f}N·m，点RMS{I['legacy_RMS_Nm']:.6f}→{I['new_RMS_Nm']:.6f}N·m。确认特征域外0、初始一致性未知80窗口，均计入节点检查；预测独立重构最大差6.63e-10N·m。独立单位为任务，节点/支路/窗口相关，未给出分布无关覆盖概率。旧56紧区间3次遗漏和历史不同批次7次遗漏不删除，不作简单7→0配对结论。

原保守外包络仍保留为C原始字段outer_lower/outer_upper；新字段calibrated_lower/upper由已测试MATLAB读取器另算，命名不覆盖旧含义。该区间只作监测，不执行机械硬限值。不同控制器的误差分布改变，读取器不为开发候选自动套用原控制器的验证区间。

## 电磁工程保存问题与独立工程修复

新扫描v1高层材料缓存未保留原生带符号小数，保存到模型的矫顽场约+1e15A/m，错误转矩约1e12N·m。即使进程0且能量收敛，全部拒绝。v2改为从原生aedt精确读取SI、直接设置并逐点回读，恢复合理转矩；随后重开检查发现同一工程修改材料使先前解无法回读，因此v2不作为“三个点均可重开”的工程交付依据。

v3每个材料状态独立工程，固定相峰值80A及原几何/电流方向，所有12PM在每次求解前按原生文件核验带符号SI；对象集与原静态源模型完整对照，72线圈边、12PM均在。每点原0.5%能量收敛通过，保存、关闭、重开后转矩差≤0.001N·m，重开前后工程SHA未变。原生读回测试最初错误沿用旋转场89对象的数量要求，已改为与原静态模型完整对象集比对，未改变几何。

{chr(10).join(fieldtable)}

静态固定角度转矩不能与旧旋转场平均121.56N·m直接混用。这三点是Br的1/0.9/0.85命名假设，不是识别的Br(T)温度曲线；没有退磁/热态损耗/真实额定结论。原v4电磁时间步长与网格证据保持冻结。新电磁参数没有替换原M_f控制机，G4公平新旧电机×新旧控制仍未完成。

## 条件热设计、成本与不确定性

保持几何包络和原场损耗链接，搜索线圈区铜占比0.5/0.6、绕组到定子热导18/27/36W/K、机壳到环境热导12/18/24W/K，共18设计，每个都算冷却0.5/1/2与非铜耗0.8/1/1.2的九个组合，共162条件。原“27”是三种铜占比×九组合，并非27个独立不确定性组合；本轮没有剔除任一组合。

按铜质量、机壳热导、内部热导的事前顺序选择，最少已测可行设计为线圈区铜占比0.5、铜{T['copper_mass_kg']:.6f}kg、绕组到定子27W/K、机壳到环境24W/K。名义连续最高{T['nominal']['continuous80_max_C']:.6f}℃，最坏组合{T['worst_continuous_C']:.6f}℃，相对假设120℃界余量{120-T['worst_continuous_C']:.6f}℃。精确周期、能量、1s/0.5s步长与独立Radau检查通过。

相对原18/12W/K假设，热导分别增加50%/100%；铜相对0.4设计增加25%，相对0.6减少约16.67%。这些都是资源成本，不能记作同资源控制收益。120℃、40℃环境和200rpm、10s通80A/50s断流工作制均仍为条件假设。电流只验证至已映射80A，不外推更高额定。Br(T)/Hc(T)、温度损耗、实测冷却/真实工作制/温限及温升留出验证缺失，真实热额定未验收。

## 复核与证据边界

- 全部原始C数值区域2418文件、{read(ROOT/'reports/C数值原始数据_SHA256.json')['bytes']}字节已列SHA-256；原生工程在求解关闭后另列索引。原始数据位于E盘，results为显式目录链接。
- 原G1的2352文件、10960108788字节及7项G0接受哈希最终只读复核通过；原证据未覆盖。
- 统计误用检查：任务/节点单位、伪重复、选择后验证、数据泄漏、缺失填零、比值定义、平均掩盖单任务损害、选择性删失败、多候选挑结果、资源变更和概率/物理外推共11项均保留边界；不把有限软件/模型重复当工程验证。
- 本轮真实完成了新计算与缺陷修复，机器状态见OPTIMIZATION_STATUS_v6.json；全部缺陷关闭标记仍为false。下一步真实额定验收需要真实材料温度/退磁数据、冷却与工作制和温升数据；本轮不替这些缺失数据编造结论。
'''
p=ROOT/'reports/方案B五项优化与独立核验报告_20261110.md';assert not p.exists();p.write_text(text,encoding='utf-8')
guide='''# 数据读取与复现

在当前MATLAB中进入本目录，执行：

```matlab
addpath('src');
[r,cfg,info]=load_optimization_case('interval80','H001');
t=(0:size(r.x,1)-1)'*cfg.numerics.Ts;
plot(t,r.tau); xlabel('时间/s'); ylabel('支路转矩/N·m');
```

原始外包络为r.outer_lower/outer_upper，新经验区间为r.calibrated_lower/upper（每行3支路×5节点按列展开）。新经验区间只验证于原执行器；开发候选不自动添加。

```matlab
[r,cfg,info]=load_optimization_case('development_v7','S003','share_e05_g75');
```

info.algorithm_override给出真实编译开关，不能把输入cfg中的旧控制增益当所有候选的实际覆盖值。软件完整生产入口为run_c_backend96；它拒绝覆盖既有run_id，应先选新的run_id，保留原结果。

完整C包的PowerShell脚本会核验程序/输入SHA、完整重算W001并对照峰值；不依赖MATLAB运行时。该例是旧观察任务的复现，新增独立控制样本数为0。

控制正式表为reports/audited_control_metrics_v2.csv，参见CONTROL_TABLES_READ_FIRST.md。原型宽表未重算的辅助列不使用。所有源、配置、失败/取消记录、原始数据索引及正常退出回执都保留。

电磁v3为每个材料状态一个独立工程；v1材料SI错误及v2单工程较早解失效均为历史失败，不作为正式三个工程交付依据。真实电磁/热额定及控制5%主门槛仍未关闭。
'''
(ROOT/'如何读取数据与复现.md').write_text(guide,encoding='utf-8')
(ROOT/'00_本轮结果从这里开始.md').write_text('''# 本轮五项优化入口

先读reports/方案B五项优化与独立核验报告_20261110.md与OPTIMIZATION_STATUS_v6.json，再看如何读取数据与复现.md。

现有MATLAB＋C生产路线、独立新80任务的更窄经验区间和条件热设计有实质改进；控制5%目标仍未通过，原控制器未替换。时序均通过1ms，但新实现最大耗时未改善。真实额定、旧MEX原生堆损坏与MATLAB冷初始化仍开放。

正式控制表为reports/audited_control_metrics_v2.csv。原型宽表辅助列有继承基线的问题，已另表逐轨迹纠正，不影响原拒绝判定；详见reports/CONTROL_TABLES_READ_FIRST.md。电磁正式工程以br_independent_v3为准，每点独立求解并关闭重开。

results是E:/B_five_optimization_20261110_v6的目录链接，数十GB数据未再复制到D盘。打包完成以外部交付校验_v6_20261110.json和实际退出回执为准。
''',encoding='utf-8')
(BASE/'最新五项优化结果_20261110.md').write_text(f'# 最新五项优化结果\n\n本轮目录：{ROOT}\n\n阅读00_本轮结果从这里开始.md。旧v4/G0/G1保持冻结。控制5%和真实额定尚未通过，当前状态以新目录机器状态与逐项报告为准。\n',encoding='utf-8')
print('FIVE_ITEM_REPORT_BUILT',flush=True)
