from pathlib import Path
import csv,json,hashlib,math,statistics

base=Path(__file__).resolve().parent
project=base.parent
run=base/'replay_week4'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
rows=read(run/'results/all_metrics.csv')
val=[x for x in rows if x['split']=='validation']
source=load(base/'evidence/replay_summary.json')
traj=load(base/'evidence/replay_trajectory_comparison.json')
guard=load(base/'evidence/guard_diagnostic_audit.json')
probe=load(base/'ansys_check/fresh_probe.json')
ascii_probe=load(base/'ansys_check/ascii_path_probe.json')
readback=load(base/'ansys_check/ascii_readback.json')
progress=load(base/'evidence/replay_progress.json')
summary=load(run/'results/week4_summary.json')

def rs(v):return [x for x in val if x['variant']==v]
def avg(v,k):return statistics.mean(float(x[k]) for x in rs(v))
def maximum(v,k):return max(float(x[k]) for x in rs(v))
def total(v,k):return sum(float(x[k]) for x in rs(v))
def cases(v):return sum(float(x['tau_peak_Nm'])>80000 for x in rs(v))
def mdtable(headers,data):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(str(y) for y in x)+' |' for x in data])

items=[('平均实际支路峰值 / kN·m','tau_peak_Nm','mean',1000),('平均原始参考角RMSE / °','angle_rmse_deg','mean',1),
 ('平均能力比例份额RMS / kN·m','capacity_share_rms_Nm','mean',1000),('各轨迹峰值中的最大实际dq电流 / A','current_peak_A','max',1),
 ('各轨迹峰值中的最大电机转速 / r/min','motor_speed_peak_rpm','max',1),('平均反向运动时长 / s','reverse_duration_s','mean',1),
 ('平均80 kN·m越限积分 / (kN·m·s)','common_excess_integral_Nms','mean',1000),
 ('平均至少一支路越限时长 / s','common_excess_any_branch_s','mean',1),
 ('平均带符号交流输入能量 / J','energy_input_J','mean',1),('平均带符号负载功 / J','load_work_J','mean',1),
 ('逐轨迹全控制耗时p95的平均 / ms','instrumented_full_control_p95_ms','mean',1)]
comparison=[]
for label,key,how,scale in items:
    fn=avg if how=='mean' else maximum
    a=fn('window_cost',key)/scale;b=fn('govern_full',key)/scale
    comparison.append([label,f'{a:.6f}',f'{b:.6f}'])
comparison += [['峰值超过80 kN·m的任务数 / 16',cases('window_cost'),cases('govern_full')],
 ['原软件性能失败 / 16',int(total('window_cost','legacy_software_failure')),int(total('govern_full','legacy_software_failure'))],
 ['末端入带并保持至少0.2 s / 16',int(total('window_cost','tail_settled_observed')),int(total('govern_full','tail_settled_observed'))]]

aliases={'window_cost':'窗口基线','govern_full':'完整治理','guard_static':'旧裕度准入','guard_global':'新全局裕度准入','guard_context_nomonitor':'上下文裕度准入','guard_context':'上下文裕度＋监测'}
group=[]
for v in aliases:
    group.append([aliases[v],f'{avg(v,"tau_peak_Nm")/1000:.3f}',f'{avg(v,"angle_rmse_deg"):.6f}',int(total(v,'legacy_software_failure')),int(total(v,'tail_settled_observed')),int(total(v,'admitted_updates'))])

def link(rel,label=None,line=None):
    p=(project/rel).as_posix()
    return f'[{label or rel}](<{p}{":"+str(line) if line else ""}>)'
controller='week4_20261026_v1/matlab/+bweek4/controller_step.m'
context='week4_20261026_v1/matlab/+bweek4/context.m'

report=f'''# 方案B完整复跑、全面性能及建模/程序审计

## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: run + validate
- Origin Date: 2026-11-05
- Verification Status: VERIFIED（176条冻结MATLAB复跑及新旧信号/指标比较）；电磁设计与热额定未完成；ANSYS空工程探针只表示接口试验
- Version Label: B_full_replay_audit_20261105_v1

## 直接结论

**完整复跑没有得到全面性能改善。电磁几何设计、热额定验证和可求解的ANSYS电机模型均未完成。程序有可复现的诊断和路径缺陷，但本批未发现导致新旧动力学数值不一致的控制求解故障。**

本次重跑范围为第四周最终冻结协议的全部176条6 s轨迹：8条已观察基线、16条机制消融、24条第一阶段开发、8条校准、24条新包络开发、96条最终配对验证。最终比较是16组对象/事件/噪声组合×6策略。不是对更早400条N=200历史结果重新抽样，也没有在这16组验证结果上调参。重跑同一批样本只验证可重复性，不增加独立验证样本量。

## 1. 复跑是否真实完成

- 6阶段176/176条DONE，FAILED回执0；全部阶段过程记录见`evidence/replay_progress.json`。阶段总调度约42.6 min（不含本轮后续逐信号比较与额外诊断）。
- 214/214项冻结控制器检查通过；8条历史基线与4条shadow回归通过。
- 8条校准和96条验证策略轨迹的保持输入窗口审计完成；另提取24条机制时程。
- 176条轨迹×17种信号，共{traj['signal_checks']}项逐数组比较，**{traj['exact_equal']}项完全一致，最大差值0**。包括时间、完整14状态、实际τ、电磁转矩、电流参考、输入电压、能力/负载及测量。
- 全部176条非计时指标检查共{source['metrics']['field_checks']}项，**差异0**。时钟和文件路径不要求相同，MAT文件头/时间元数据不以二进制同一作为物理复现要求。
- 131份控制/模型源码与原第四周目录逐文件SHA-256一致；只在新副本的`protocol.json`与`prepared_jobs.mat`里重定位已失效旧根路径，数值、种子、阈值和校准保持不变，见`replay_week4/evidence/path_rebase_receipt.json`。
- MATLAB退出日志仍记录`Settings`未定义；本轮各阶段进程退出码为0且回执完整。保留该环境异常，不以退出警告推翻已完成仿真，也不将其隐去。

复现结论：**本次检查的动力学信号与非计时指标可精确复现。** 这不是工程安全验证。

## 2. 全面性能：完整治理相对窗口基线

{mdtable(['指标（16组新验证）','窗口基线','完整治理'],comparison)}

总体平均实际峰值由59.415增至61.787 kN·m，增加约3.99%；四组预设重载的平均峰值由87.615增至97.104 kN·m，增加10.830522%。原始参考角RMSE、份额偏差、反向运动、实际电流与越限代价均有明显退化。

也存在局部改善：F003峰值84.070→72.274 kN·m，F007为89.106→86.157 kN·m，峰值超80 kN·m的任务数由4减为3。但F011峰值升到138.178 kN·m，F015峰值91.809 kN·m且RMSE达12.250°；平均越限积分仍由0.097624增到0.550359 kN·m·s。局部峰值下降不足以支持“全面改善”。

带符号输入能量和负载功在失败轨迹中可能为负，伴随明显倒退，不能解释为节能或效率提高。模型没有变流器损耗、直流母线能量管理和实际保护动作。80 A是电流参考幅值约束，电气状态未被截断；完整治理中实际电流最大207.089 A，提示不能把参考限幅等同实际电流安全。该数值属于当前假设模型，不预测真实设备损伤。

耗时包括诊断和候选求解。完整治理的桌面MATLAB控制耗时平均p95约6.756 ms，重载约24.671 ms，均高于1 ms协调周期；这说明当前脚本没有证明实时部署能力，不能将桌面计时当成硬件最坏执行时间。

## 3. 六策略对照及准入是否有效

{mdtable(['策略','平均峰值/kN·m','平均原始RMSE/°','失败/16','末端完成/16','总量介入更新数'],group)}

四种准入策略都回到窗口基线。已有逐点审计确认其最大指令差约9.34×10⁻⁸ N·m、实际转矩差约2.64×10⁻⁹ N·m，在当前尺度上无实质介入；零介入结论同时有全指令/轨迹证据，并非只依赖“admitted”计数字段。候选提出改变不等于最终执行改变，监测也没有证明额外主动控制收益。

所有候选仍未通过预定的综合继续门槛（重载平均实际降峰≥5%、所有配对峰值恶化≤1%、RMSE恶化≤5%、无新增失败/未完成、无数值故障）。本批求解器与候选数值故障均为0；主要失败在控制任务可行性和方法效果，不是本批数值求解器崩溃。

## 4. 电磁几何设计、热额定与ANSYS到底完成到哪里

| 工作 | 目前可核实状态 |
|---|---|
| 继承电机参数/单位审计、6 s任务谱 | 已有；仍是M_f假设模型的数据接口 |
| 新拓扑/尺寸/绕组→成组电参数与惯量映射 | 未完成，`motor_model_export.m`仍为拟建接口，未找到可验收M_ref/M_new |
| 材料B–H/温度曲线、网格收敛、磁链/电感/损耗/转矩脉动提取 | 未完成 |
| 温升状态、冷却、热阻热容、工作制与连续/短时额定验证 | 未完成；14状态对象无热状态，6 s RMS不是热额定 |
| 历史ANSYS工程 | 仅4271字节接口探测壳工程，未保存电机设计、几何或求解结果 |
| 本次Maxwell空设计接口检查 | 当前B路径下可创建空二维设计，但Save失败；纯英文E盘目录下创建、保存及重新打开成功 |
| ANSYS电机模型 | 未完成；新探针仍为0个片体、0个实体、0个求解设置的空设计，未执行场求解 |

新探针回读：`designs={readback.get('designs')}`，`sheets={readback.get('sheets')}`，`solids={readback.get('solids')}`，`setups={readback.get('setups')}`。旧“创建二维设计失败”的状态不能原样当作当前结论：本次创建已成功，问题出在当前B目录下保存；纯英文工作路径是已验证的规避办法。尚未逐字符定位路径兼容性，不能笼统断言所有中文路径都不支持，也没有证据断言许可证不足。

原始探针、当前路径探针、英文路径探针和重开回执均保存在`ansys_check/`。新英文路径为`E:/B_motor_probe_20261105_v1`；其空工程证据副本为`ansys_check/ascii_interface_probe_EMPTY.aedt`，不是电机设计成果。

ANSYS官方脚本资料确认`InsertDesign('Maxwell 2D',…, 'Magnetostatic','')`及`Save()`的调用形式；调用返回失败不能仅凭语法名称推断原因。参见[2024 R2 Maxwell Scripting Guide](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/PDFs/MaxwellScriptingGuide.pdf)、[InsertDesign](https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v251/en/Subsystems/Maxwell/Subsystems/Maxwell%20Scripting/Content/InsertDesign.htm)。热额定还须有损耗、散热与温度验证输入，参考[ANSYS Motor-CAD thermal calibration model](https://ansyshelp.ansys.com/public/Views/Secured/MotorCAD/v252/en/Motor-CAD_UG/MotorCAD/topics/2d_calibration_model.html)。

## 5. 程序缺陷：已定位的事实与影响

### P1：准入策略的可行性诊断字段继承了基线，可能误报

位置：{link(controller,'controller_step.m',59)}和{link('week4_20261026_v1/dependency/week3_matlab/+bweek3/decorate.m','decorate.m',4)}。

guard组合后执行`alloc=base`，更新了预测值，却没有更新`nominal_output_excess_Nm`、`limit_Nm`等输出诊断；再调用`decorate(d,[],…)`时默认把`~b_output_infeasible`当作硬可行。基线使用无限输出界，这些字段因而能给出错误的“可行/超限0”。

本次逐条复算64条guard轨迹：**{guard['false_hard_feasible_vs_tight_updates']}个更新被旧字段标成硬可行，但收紧约束仍有超限；其中{guard['false_hard_feasible_vs_nominal_updates']}个更新即使不加裕度也超80 kN·m名义预测界**。存储的名义超限峰值为0，按实际下发预测重算的峰值为{guard['actual_recomputed_nominal_excess_peak_Nm']/1000:.6f} kN·m。注意这是名义预测越界，实际τ越界须另算，不能混淆。

影响：会污染“硬可行步数/名义超限”等派生报告。不会改变本轮控制输出，也没有改变以实际τ与原始任务判定的负结论。`w4_execution_tightened_excess_Nm`正确保留了越界，故当前主结论仍能审计。修复应在U最终确定后统一重算名义/收紧超限，明确“未强制输出约束”与“检查后满足”的区别。

### P1：复跑脚本未完成目录迁移

位置：{link('week4_20261026_v1/replay_in_new_folder.ps1','replay_in_new_folder.ps1',8)}、`config/protocol.json`及`prepared_jobs.mat`。目录已经搬迁，历史根路径仍为不存在的`D:/三电机设计与实际支路峰值约束`。仅复制文件直接运行会找不到第三周参考数据。

本次已复用已有路径重定位助手，只在新副本更正路径并断言数值不变；原冻结代码未覆盖。应将迁移助手接入正式复跑入口，并在开始前检查全部外部依赖。另应显式调用派生汇总入口，避免误把仅有DONE轨迹当成完整交付。

### P2：上下文分类阈值写死，与配置存在分叉风险

位置：{link(context,'context.m',6)}与{link(controller,'controller_step.m',46)}。前者固定使用0.85、0.05°、−0.05°/s，后者从JSON读取guard阈值。当前冻结配置恰好相同，不影响这次结果；未来只改JSON时，两处规则会分叉。已构造0.08°误差、配置容差0.10°的反例：准入误差条件本可通过，而分类仍标stress。应共用一份阈值契约，并重新校准后在新样本验证，不能随意改验证后阈值。

### P2：介入计数只看总量，可能漏掉纯差模变化

位置：{link(controller,'controller_step.m',64)}。条件只检查`abs(sum(U)-sum(Ub))>.02`；例如三支路分别变化(+1,−1,0) N·m时，总量不变但控制已改变，计数仍可能为0。应同时记录向量介入、总量介入和各自容差。本轮四种guard的零介入另有完整指令/状态比较证据，所以不能据这个潜在计数缺陷推翻当前零介入结论。

### 工程限制：物理保护、长期热状态及任务供给没有闭合

这不应全部归咎为代码写错：当前模型本就没有机械限位、温度、真实过流跳闸和DC母线保护。它允许失败轨迹继续倒退/高电流，用于观察失败机制；但不够预测设备极限工况。完整治理在供给本已紧张时继续削减总量，任务准入又拒绝全部实质介入，是需要重新设计的控制逻辑问题。继续增加经验开关不足以建立有效降峰。

## 6. 后续处理顺序

1. 首先修正诊断字段、配置与可复现路径接口，重新生成报告；这类修复应证明U和原动力学轨迹保持一致。
2. 明确原始变桨任务和可持续总支撑能力。已报告重载下名义静态能力约164.949～175.942 kN·m，小于设定180 kN·m负载；该比较有i_d=0、零速、名义磁链等条件，不能直接当实际扩容数值。
3. 需要继续控制研究时，在已观察开发样本上设计任务保持与支撑能力预测，再冻结全新验证；本次F样本只用于审计与复现，不反复搜索至“转好”。
4. 电机主线应另立可验收的M_ref工程：闭合绕组/材料/几何和额定路线，利用已验证英文工作路径开展建模、参数提取与网格/解析对照；之后才有M_new与控制四组合比较。
5. 热额定需要工作制、损耗和散热边界与温度验证。本次6 s电流RMS只提供任务输入。

## 7. 11项统计/解释风险审查

| 检查 | 本次处置 |
|---|---|
| Simpson反转 | 同时报告全16组、预设重载4组与逐样本异质性，未用总体均值遮蔽局部变化 |
| 生态谬误 | 任务为样本单位；支路与控制更新不作为独立试验 |
| Berkson选择偏差 | 保留全部冻结样本，范围限于原抽样/假设对象 |
| 碰撞变量偏差 | 不按介入成功与否过滤验证样本；上下文仅是策略定义 |
| 基础率忽略 | 同时报告失败3/16和完成13/16，而非只列成功样本 |
| 均值回归 | 旧极端W/R样本只作机制开发；F任务按原冻结协议配对；重复F运行不算新证据 |
| 幸存者偏差 | 性能失败和未完成保留，未删去高电流/倒退轨迹 |
| 多处寻找效果 | 保留局部改善和全体负结果；未新增p值/显著性选择 |
| 分析路径自由度 | 冻结阈值/种子/评价门槛，路径修正只影响文件定位 |
| 相关当因果 | 闭环消融只能支持所测模型内机制判断，不证明唯一因果/设备效果 |
| 反向因果 | 反馈耦合使时间相关不能直接归为单通道原因 |

11/11已检查；本报告为有限配对样本的描述性比较，不给总体安全率或实机可用性保证。

## 8. 文件入口

- `全面性能复跑汇总.csv`：开发/验证各方法、全体/重载的全面指标。
- `evidence/replay_metric_comparison.json`及CSV：17,776项指标比较。
- `evidence/replay_trajectory_comparison.json`及CSV：2,992项全信号比较。
- `evidence/replay_source_hash_comparison.csv`：131份源码哈希。
- `evidence/guard_diagnostic_audit.json`及CSV：误报字段逐轨迹审计与阈值反例。
- `replay_week4/results/`：全部新MAT、逐任务回执、窗口误差、事件、电机谱及门槛。
- `ansys_check/`：三个新接口检查回执与明确标为空设计的工程。

本报告不覆盖或重写论文初稿；论文若继续使用旧硬可行性字段，应先按本次审计更正。
'''
(base/'00_复跑与全面审计结论.md').write_text(report,encoding='utf-8')
status={'date':'2026-11-05','rerun_trajectories':176,'physical_signal_exact_checks':traj['signal_checks'],
 'physical_max_difference':traj['maximum_absolute_difference'],'metric_checks':source['metrics']['field_checks'],
 'metric_mismatches':source['metrics']['mismatches'],'source_files_equal':source['source_exact'],
 'comprehensive_performance_improved':False,'all_pilot_gates_failed':all(not x['pass_pilot_gate'] for x in summary['pilot_decisions']),
 'electromagnetic_geometry_design_complete':False,'thermal_rating_validation_complete':False,'ansys_motor_model_complete':False,
 'ansys_ascii_empty_design_create_save_reopen_pass':readback['status']=='READBACK_PASS',
 'ansys_current_B_path_save_failed':probe.get('failed_stage')=='save_design','guard_diagnostic_audit':guard,
 'scope':'Frozen Week4 current protocol. No retuning, no new independent validation, no motor electromagnetic/thermal solve.'}
(base/'验收状态.json').write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')
inventory=[]
for p in project.rglob('*.aedt'):
    if base in p.parents:continue
    s=p.read_text(encoding='utf-8',errors='ignore')
    inventory.append({'path':str(p),'size':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),
     'has_AnsoftDesign_block':"$begin 'AnsoftDesign'" in s,'has_Maxwell2DDesign_block':"$begin 'Maxwell2DDesign'" in s})
(base/'ansys_check/原B工程清单.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'report_created':True,'trajectories':176,'historical_aedt_files':len(inventory),'all_signals_exact':traj['all_exact']},ensure_ascii=False))
