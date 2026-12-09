from pathlib import Path
import csv,json,sqlite3
out=Path(__file__).resolve().parent.parent
rows=list(csv.DictReader((out/'01_总台账/字段字典.csv').open(encoding='utf-8-sig')))
text='''
actual_1ms_error_max_Nm|N·m|实际下一1ms支路转矩与当前名义首节点预测的最大绝对误差
actual_output_excess_any_branch_time_s|s|按策略自身界，任一支路超界的采样累计时长；无约束基线可能恒0
actual_output_excess_branch_time_s|branch·s|按策略自身界累加三支路超界时间；不是系统单次持续时长
actual_output_excess_integral_Nms|N·m·s|按策略自身界累加全部支路正越界量的时间积分
angle_peak_deg|deg|相对原始参考的叶片角度误差最大绝对值
applied_margin_trajectory_covered|flag|策略记录裕度是否覆盖整条实际1ms误差；拒绝候选时仍只是诊断包络
case_id|identifier|各版本内的样本标识；跨版本须结合版本/任务指纹使用
common_excess_any_branch_s|s|共同研究界下任一支路实际超界的采样累计时长
common_excess_branch_s|branch·s|共同研究界下各支路实际超界时间之和
common_excess_integral_Nms|N·m·s|共同研究界下各支路实际正越界量积分之和
completion_confirmed_s|s|首次连续进带0.2s的确认时刻；不代表以后不再出带
completion_delay_after_raw_reference_end_s|s|首次进带确认时刻减原始参考结束时刻；未观察时NaN
completion_observed|flag|是否存在首次连续0.2s的角度/速度进带区间
consistency_residual_max_Nm|N·m|当前观测τ估计与上次已执行指令首节点预测之差的最大值；不是真值误差
constraint_residual_Nm|N·m|原基础输入边界和总和等式残差最大值；不含输出约束验收
control_updates|updates|协调控制更新次数
cost|dimensionless|继承排序分数：角RMSE/0.1+0.2容量共享RMS/2000+0.05峰值/80000，失败加100；非新算法优化目标
current_estimate_excess_steps|updates|当前τ估计超过控制器该策略所用输出界的更新数；不同界不能直接比较
current_excess_A|A|实际dq电流幅值超过cfg.plant.Imax的最大值；未用时变真能力，参见true_current_excess字段
current_failure|flag|继承判据：扣除规定瞬态窗口后的真能力超流峰值≥2 A
current_peak_A|A|实际dq电流幅值hypot(id,iq)的全轨迹峰值
drive_limit_delay_A|A|请求iq参考与局部真能力裁剪后参考的最大绝对差
empirical_audit_available|flag|本次评价是否提供audit_margin；无该包络时相关覆盖字段不适用
evaluation_limit_Nm|N·m|common_excess系列采用的统一研究界；非机械允许额定
excess_integral_A_s|A·s|按时变真能力计算的各支路电流正超额积分之和
executed_1ms_uncovered_branch_points|branch-points|1ms实际误差超审计裕度的支路点数；不是独立试验数
executed_total_change_impulse_Nms|N·m·s|第四周实际下发总量相对基础可行总量的绝对差积分
executed_total_change_max_Nm|N·m|第四周实际下发总量与基础可行总量的最大绝对差
executed_trajectory_covered|flag|整条实际1ms误差是否全被audit_margin覆盖；需empirical_audit_available为真
execution_tightened_excess_peak_Nm|N·m|第四周执行指令的名义预测对记录裕度收紧界的最大超出；不是实际τ越界
execution_tightened_violation_updates|updates|第四周上述收紧名义超出大于0.02 N·m的更新数
fallback_count|updates|motion.fallback标记总数；应与输出不可行回退的版本语义分开
final_error_deg|deg|记录末端相对原始参考的角误差绝对值
final_tight_hard_infeasible_steps|updates|第三周最终收紧硬界未满足次数；W4 guard继承字段不用于准入结论，应看execution_tightened系列
governor_active_duration_s|s|authority小于0.999的协调更新累计时间
instrumented_full_control_max_ms|ms|单轨迹仪器化完整控制调用的最大桌面耗时；非WCET
instrumented_full_control_p50_ms|ms|单轨迹仪器化完整控制调用的桌面耗时中位分位数
local_reference_violation_A|A|已经局部裁剪的iq参考相对时变真能力的最大正超出
max_raw_governed_deflection_deg|deg|治理参考与原始参考角度的最大绝对差
max_relaxed_constraint_residual_Nm|N·m|第三周按所用松弛预算计算的名义约束残差；失败回退及W4字段适用性需另查
max_total_governance_change_Nm|N·m|第三周治理总量相对原基础总量的最大绝对改变量
method_id|identifier|指标行的方法标识；周实验常与variant相同，历史S6采用原方法名
min_governor_authority|dimensionless|记录内参考治理authority的最小值
minimum_blade_angle_deg|deg|第四周实际叶片角度记录的最小值
minimum_blade_speed_deg_s|deg/s|第四周实际叶片角速度记录的最小值
monitor_block_updates|updates|第四周一致性监测拒绝标记计数；可与任务拒绝重叠，也可能没有实质候选改变量
motor_speed_peak_rpm|rpm|三台电机机械转速绝对值的全轨迹峰值
nominal_prediction_excess_peak_Nm|N·m|策略记录的名义节点输出最大超界量；无约束策略可为0，不代表实际安全
numeric_failure|flag|旧study.evaluate保留字段，初始化为false；不是逐步数值回退的可靠替代
observer_rmse_Nm|N·m|协调采样点的τ观测估计与真支路τ之差，跨支路和时间求RMS
offline_replay_diagnostic|flag|第四周reference_replay/request_replay标记；不能将离线重放当部署收益
optimization_failure|flag|旧性能判据：fallback_count>0
output_fallback_steps|updates|W2表示输出不可行后回退窗口；W3表示数值失败回退；禁止跨版本直接同义汇总
output_infeasible_steps|updates|初始固定总量名义硬输出集合不可行次数；W4被拒绝候选另看候选/准入日志
physical_failure|flag|继承current_failure或voltage_failure或speed_failure
proposed_total_change_impulse_Nms|N·m·s|第四周治理候选相对基础总量的绝对差积分，即使候选未执行也计算
recovery_enabled|flag|根据recover/govern名称前缀生成的继承标记；W4准入和消融不能只按此字段解释
recovery_steps|updates|第三周统一松弛恢复被调用的记录数；不同W4分支的继承标记需看实际实现
reverse_duration_s|s|第四周叶片速度低于−0.05°/s的采样累计时间
saturation_fraction|fraction|电流环电压饱和布尔值对全部时间×支路单元取均值
scenario_class|category|1正常、2能力下降、3重载、4迟报；场景频率是试验设计而非实机频率
share_rms_Nm|N·m|实际各支路τ相对三支路即时均值的RMS；与容量加权共享误差不同
shifted_case|flag|case_id以S开头的第二周显式平移案例；不代表其他新样本没有随机事件时刻
shortfall_impulse_Nms|N·m·s|共同请求与最终可行总量之差的绝对值积分
slack_integral_Nms|N·m·s|第三周最小统一名义松弛的时间积分；正松弛并非输出硬界满足
solver_p95_ms|ms|分配器solve_seconds的单轨迹P95；与完整控制调用耗时不同
source_index|identifier|旧冻结样本索引；−1表示新生成样本，不是缺失值需要插补
speed_failure|flag|继承软件判据：电机机械速度绝对峰值≥600 rpm；不是已核实机械额定
split|category|该次运行保存的样本用途；另用current_use记录后续复用关系
tail_rmse_deg|deg|记录最后1s内相对原始参考的角度RMSE
tail_settled_confirmed_s|s|末端持续入带起点加0.2s；未观察时NaN
task_block_updates|updates|第四周原始角误差/负速度/支撑利用率准入拒绝标记次数
task_id|identifier|所在运行批次的任务序号，不是跨版本唯一标识；请用run_id
total_command_variation_Nm|N·m|第四周相邻协调更新的下发总指令变化绝对值之和
total_governance_absolute_impulse_Nms|N·m·s|第三周总量治理改变量绝对值积分
tracking_failure|flag|继承软件判据：原始角误差峰值≥3°或末1s RMSE≥0.2°
true_current_excess_after_grace_A|A|实际dq电流超时变真能力峰值，排除起始0.05s和能力突变后0.01s窗口
true_current_excess_peak_A|A|全轨迹实际dq幅值超时变真能力的最大正值，保留电气暂态
variant|identifier|当前周实验分支名；必须结合版本辨别同名实现
voltage_failure|flag|继承软件判据：电压矢量峰值>真Udc/√3加数值容差
voltage_peak_V|V dq|已施加d/q电压矢量幅值峰值，不是线RMS电压
wall_seconds|s|单条仿真执行的墙钟时间；不包括全部整理/分析耗时
'''
extra={}
for line in text.strip().splitlines():
 k,u,d=line.split('|',2);extra[k]=(u,d)
for r in rows:
 if r['field'] in extra:r['unit'],r['definition']=extra[r['field']];r['definition_status']='已核对字段实现及版本差异'
assert all(not r['definition'].startswith('保留原始字段；本次未') for r in rows)
with (out/'01_总台账/字段字典.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
p=out/'_build/workbook_data.json';data=json.loads(p.read_text('utf-8'))
for r in rows:
 for k in ('present_rows','blank_cells','nonfinite_cells'):r[k]=int(r[k])
data['dictionary']=rows;p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
con=sqlite3.connect(out/'01_总台账/B方案数据总库.sqlite')
con.execute('CREATE TABLE IF NOT EXISTS field_dictionary(field TEXT PRIMARY KEY,unit TEXT,definition TEXT,applicability TEXT,definition_status TEXT)')
con.executemany('INSERT OR REPLACE INTO field_dictionary VALUES(?,?,?,?,?)',[(r['field'],r['unit'],r['definition'],r['applicability'],r['definition_status']) for r in rows]);con.commit();con.close()
print('FIELD_DICTIONARY_COMPLETE',len(rows))
