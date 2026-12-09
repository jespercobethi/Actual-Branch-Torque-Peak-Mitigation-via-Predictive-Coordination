"""Report frozen acceptance exactly; no controller, evaluator or threshold mutation."""
from pathlib import Path
import csv,json,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def table(rel):return list(csv.DictReader((ROOT/rel).open(encoding='utf-8-sig')))
def run():
    assert not (ROOT/'G1_CURRENT_STATUS.json').exists(),'Refuse replacing an acceptance result'
    process_names=['handoff_benchmark','calibration_retry01','calibration_post','calibration_independent','calibration_held_readback_retry01','validation','stress','validation_post','validation_independent','validation_held_readback','validation_empirical','validation_statistics','stress_independent']
    processes={name:read(f'evidence/{name}_process.json') for name in process_names}
    assert all(p['actual_exit_code']==0 and not p.get('timed_out',False) for p in processes.values())
    active=read('config/validation_stage.json')['algorithm_manifest']
    frozen_files={}
    for manifest in [active,'evidence/acceptance_frozen.json','evidence/calibration_frozen.json']:
        for item in read(manifest)['files']:
            assert sha(ROOT/item['path'])==item['sha256'],item['path'];frozen_files[item['path']]=item['sha256']
    for item in read('evidence/starting_sources.json')['files']:assert sha(ROOT/item['path'])==item['sha256']
    v=read('reports/validation_independent.json');s=read('reports/stress_independent.json')
    assert v['paired_tasks']==80 and v['raw_trajectories']==160 and v['independent_validation']
    assert s['paired_tasks']==16 and s['raw_trajectories']==32
    assert all(z['resources_tasks_noise_identical'] and z['raw_metrics_match'] for z in [v,s])
    held=read('reports/validation_held_artifact_audit.json');emp=read('reports/validation_empirical_audit.json')
    stats=read('reports/validation_descriptive_statistics.json');lat=read('evidence/handoff_latency_10000.json')
    protocol=read('config/frozen_algorithm.json')
    assert lat['outer_p99_ms']==protocol['outer_latency_p99_ms'] and lat['outer_max_ms']==protocol['outer_latency_max_ms']
    assert lat['full_stack_p99_ms']==protocol['additional_serial_stack']['p99_ms'] and lat['full_stack_max_ms']==protocol['additional_serial_stack']['max_ms']
    assert lat['target_met']==protocol['additional_serial_stack']['one_ms_target_met']
    assert lat['native_binary_sha256']==sha(ROOT/'native/bin/g1_handoff_controller_mex.mexw64')
    assert datetime.datetime.fromisoformat(processes['handoff_benchmark']['end_utc'])<datetime.datetime.fromisoformat(processes['validation']['start_utc'])
    rows=table('results/validation/summary.csv');candidate=[r for r in rows if r['variant']=='blade_handoff'];base={r['case_id']:r for r in rows if r['variant']=='window_cost'}
    intervention=dict(tasks_with_executed_vector_change=sum(float(r['vector_intervened_updates'])>0 for r in candidate),
        tasks_with_executed_total_change=sum(float(r['total_intervened_updates'])>0 for r in candidate),
        vector_changed_updates=sum(int(float(r['vector_intervened_updates'])) for r in candidate),
        total_changed_updates=sum(int(float(r['total_intervened_updates'])) for r in candidate),
        peak_improved_with_executed_intervention=sum(float(r['vector_intervened_updates'])>0 and float(r['tau_peak_Nm'])<float(base[r['case_id']]['tau_peak_Nm'])-1e-6 for r in candidate))
    runtime_pass=lat['outer_p99_ms']<=.8 and lat['outer_max_ms']<=1 and lat['updates']==10000
    passed=v['decision']['development_or_validation_performance_pass'] and runtime_pass and intervention['peak_improved_with_executed_intervention']>0
    stress_gates=s['decision'];stress_no_harm=all(val for key,val in stress_gates['primary_existing_gates'].items() if key!='heavy_mean_peak_reduction_at_least_5') and stress_gates['additional_performance_pass']
    status='G1_PRIMARY_FINITE_MODEL_GATE_PASS' if passed else 'G1_PRIMARY_FINITE_MODEL_GATE_FAIL'
    outcome=dict(status=status,date_jst=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).isoformat(),
        scope='80 newly held-out paired synthetic M_f tasks, original resources/reference/noise, frozen original/additional sample gates and original outer-controller runtime scope only',
        primary_validation=v['decision'],stress_separate=s['decision'],stress_noninferiority_pass=bool(stress_no_harm),stress_full_peak_and_performance_pass=stress_gates['development_or_validation_performance_pass'],
        frozen_files_verified=len(frozen_files),starting_model_sources_verified=len(read('evidence/starting_sources.json')['files']),
        same_resources_tasks_noise=True,independent_raw_checks=v['independent_checks'],
        held_window_readback=held,empirical_margin_audit=emp,descriptive_statistics='reports/validation_descriptive_statistics.json',
        nonzero_executed_intervention=intervention,
        original_outer_runtime_pass=bool(runtime_pass),runtime=lat,
        extra_serial_current_PI_stack_target_pass=bool(lat['target_met']),hardware_WCET_certified=False,
        physical_motor_or_thermal_acceptance=False,actual_branch_hard_limit_certified=False,
        native_arbitrary_start_exit_bug_globally_fixed=False,old_G0_outputs_overwritten=False,
        old_development_budget_strictly_met=False,development_lineage='evidence/development_lineage.json',
        source_plan_sha256=read('evidence/starting_sources.json')['plan_sha256'],
        acceptance_manifest_sha256=sha(ROOT/'evidence/acceptance_frozen.json'),process_exit_codes={name:p['actual_exit_code'] for name,p in processes.items()})
    (ROOT/'G1_CURRENT_STATUS.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding='utf-8')
    d=v['decision'];pm=stats['primary_heavy_peak_reduction'];metric={r['metric']:r for r in stats['metrics']}
    lines=['## Material Passport','','- Origin Skill: academic-research-suite / experiment-agent','- Origin Mode: validate','- Origin Date: 2026-11-09','- Verification Status: VERIFIED','- Version Label: G1_handoff_v3_final','','## 验收结论','',
        f"**{'通过' if passed else '未通过'}：G1 新独立样本控制性能门槛（原运动控制器计时口径）。** 状态：`{status}`。",'',
        '主验收为 V001—V080 的 80 个新配对任务，包含 20 个预定义重载任务，共 160 条 6 s 轨迹。基线与新控制器使用同一个冻结假设电机 M_f、资源、真实负载、原始角度/速度参考和耦合噪声。K24 为新校准，旧 v2 校准已降为 v3 的已观察开发资料。',
        f"原始信号独立复算 {v['independent_checks']} 项检查通过；源文件与评价/校准文件哈希复核通过。",'',
        '| 项目 | 结果 | 门槛 |','|---|---:|---|',
        f"| 重载平均实际支路峰值下降 | {d['heavy_mean_peak_reduction_percent']:.6f}% | ≥5% |",
        f"| 全体平均峰值 | {d['mean_baseline_peak_Nm']/1000:.6f} → {d['mean_candidate_peak_Nm']/1000:.6f} kN·m | 不增加 |",
        f"| 单任务峰值最大增幅 | {d['worst']['peak_harm_pct']:.9g}% | ≤1% |",
        f"| 单任务原始 RMSE 最大增幅 | {d['worst']['RMSE_harm_pct']:.6f}% | ≤5% |",
        f"| 单任务实际电流峰值最大增幅 | {d['worst']['current_harm_pct']:.9g}% | ≤1% |",
        f"| 单任务容量份额 RMS 最大增幅 | {d['worst']['share_harm_pct']:.9g}% | ≤5% |",
        f"| 反向运动最长额外时长 | {d['worst']['reverse_extra_s']:.9g} s | ≤0.01 s |",
        f"| 最小叶片速度最差额外下降 | {d['worst']['reverse_speed_worsening_deg_s']:.9g} °/s | ≤0.05 °/s |",
        f"| 首次完成任务数 | {d['baseline_completion_count']} → {d['candidate_completion_count']} /80 | 无损失 |",
        f"| 末端持续完成任务数 | {d['baseline_tail_settled_count']} → {d['candidate_tail_settled_count']} /80 | 无损失 |",
        f"| 运动控制器 p99 / 最大耗时 | {lat['outer_p99_ms']:.4f} / {lat['outer_max_ms']:.4f} ms | ≤0.8 / ≤1 ms |",'',
        '原始与新增各门槛的逐项布尔结果、全部逐任务比值和失败记录见 `reports/validation_independent.json`，不以均值替代最差任务门槛。越限积分容差固定为 1e−6 N·m·s，时长容差固定为 0.0001 s，均在访问 V80 前由 K003/K007 步长复核冻结。','',
        '## 完成时间与描述性区间','',
        f"重载峰值下降的配对任务 bootstrap 95% 描述性区间为 [{pm['percentile_95_CI'][0]:.6f}, {pm['percentile_95_CI'][1]:.6f}]%。原验收仍按预声明点估计及逐任务门槛，区间不改变阈值。",'',
        '| 指标 | 基线均值 | 新方法均值 | 新−旧 |','|---|---:|---:|---:|']
    for name in ['angle_rmse_deg','current_peak_A','capacity_share_rms_Nm','reverse_duration_s','completion_confirmed_s','tail_settled_confirmed_s']:
        m=metric[name]
        if m['observed_pairs']:
            lines.append(f"| {name} | {m['baseline_mean']:.9g} | {m['candidate_mean']:.9g} | {m['mean_candidate_minus_baseline']:.9g} |")
    lines+=['','完成按原始误差±0.05°、速度±0.05°/s并连续保持≥0.2 s判定。首次完成与末端持续完成分别统计；未完成不填零，不从完成率中删除。时间单位为自任务开始的 s。完整条件说明、删失计数、逐任务值及配对区间见统计 JSON/CSV。','',
        '## 实际介入与方法边界','',
        f"非零向量介入任务 {intervention['tasks_with_executed_vector_change']}/80，总量介入任务 {intervention['tasks_with_executed_total_change']}/80；有实际向量介入且配对峰值下降的任务 {intervention['peak_improved_with_executed_intervention']}/80。动作差值相对同一当前状态下的基线动作，不伪称两条闭环轨迹的逐时相等保证。",'',
        '修复把高负载执行器 ZV 指令整形与快/慢负载观测补偿交接分开：当负载下降而快慢估计尚未一致时，不立即交回滞后的慢观测器。参数、参考和资源未扩容。经典 ZV 整形本身不是新发明。详见 `控制修复方法与证据边界.md`。','',
        '## 经验误差覆盖','',
        f"独立回读 {held['windows']} 个保持输入窗口、{held['node_rows']} 个节点行。逐策略包络完全沿用 K24 冻结值，未用 V80 重新放宽。",'',
        '| 策略 | 节点行 | 未覆盖行 | 全节点覆盖轨迹 | 确认越出特征范围的窗口 | 特征不可用窗口 |','|---|---:|---:|---:|---:|---:|']
    for r in emp['policy_summaries']:
        lines.append(f"| {r['variant']} | {r['node_rows']} | {r['missed_node_rows']} | {r['all_nodes_covered_trajectories']}/80 | {r['confirmed_out_of_domain_windows']} | {r['unavailable_feature_windows']} |")
    lines+=['','基线没有快速观测器特征，该特征不可用时不填零，也不等同于确认越出数值范围。初始一致性残差不可用同样单列。所有遗漏与域外窗口保留在 empirical CSV；这不是连续时间、真实闭环或机械硬约束安全证明。80 kN·m 仍为研究评价界，`checked_not_enforced` 不改为强制满足。','',
        '## 应力任务与剩余限制','',
        f"S001—S016 共 32 条轨迹单列。应力任务不退化门槛：{'通过' if stress_no_harm else '未通过，适用范围受限'}。应力重载分类的平均峰值下降 {stress_gates['heavy_mean_peak_reduction_percent']:.6f}%，{'达到' if stress_gates['primary_existing_gates']['heavy_mean_peak_reduction_at_least_5'] else '未达到'}5%；若将5%降峰目标也逐项施加于此应力队列，完整门槛{'通过' if stress_gates['development_or_validation_performance_pass'] else '未通过'}。因此主队列的结论不得扩展为所有命名应力边界均达到5%降峰。具体失败、幅度与原始数据见 `reports/stress_independent.json`，不混入 V80 修补主门槛。",'',
        f"额外把十次本地电流 PI 串行计入同一 1 ms 区间，p99={lat['full_stack_p99_ms']:.4f} ms、最大={lat['full_stack_max_ms']:.4f} ms；额外全栈 1 ms 目标{'通过' if lat['target_met'] else '未通过'}。保留全部计时样本，不删除异常值，不宣称硬件 WCET。",'',
        'MATLAB 首次入口类型错误与退出原生崩溃、Python 回读默认编码错误、已淘汰控制候选均保留。成功的本轮长会话不能证明任意 MATLAB 启停路径已修复。历史开发轮次与实际计算量超过最初预算，见 development_lineage，不能声称严格遵守最初两轮限制。',
        'G1 不等于 G2/G3/G4：真实材料/几何/电磁/热额定、再生母线、实机和四组合验证均不能由本结果替代。','',
        '## 模型能量账本','',
        '| 能量项 | 基线均值 J | 新方法均值 J | 新−旧 J |','|---|---:|---:|---:|']
    for r in stats['modeled_energy_descriptive_only']:
        lines.append(f"| {r['metric']} | {r['baseline_mean_J']:.9g} | {r['candidate_mean_J']:.9g} | {r['mean_difference_J']:.9g} |")
    energy={r['metric']:r for r in stats['modeled_energy_descriptive_only']}
    percentages={key:100*energy[key]['mean_difference_J']/energy[key]['baseline_mean_J'] for key in ['signed_AC_J','positive_AC_J','losses_J']}
    lines+=['',f"模型净 AC 输入变化 {percentages['signed_AC_J']:+.6f}%，正向 AC 输入变化 {percentages['positive_AC_J']:+.6f}%，损耗变化 {percentages['losses_J']:+.6f}%。这些小幅代价保留，不能称为所有能量指标均改善。"]
    lines+=['','能量为原仿真电气/机械方程与左端采样账本。AC 回送不等于已验证的直流母线再生容量；能量差值按实报告，不属于本轮预声明不退化硬门槛。','',
        '## 统计解释检查','',
        '11/11 项已检查。实验单位为完整配对任务，窗口、节点和支路不是额外独立样本。','',
        '| 项目 | 处置/边界 |','|---|---|',
        '| Simpson 反转 | 原总体与预定义重载分别报告，逐任务不退化另检；不以总体均值掩盖单例 |',
        '| 生态谬误 | 只推断本假设模型任务集，不推出所有电机或真实风机 |',
        '| Berkson/筛选偏差 | V80 保留全部预登记任务，失败不删除 |',
        '| 碰撞变量偏差 | 无后验协变量筛选；任务类别先冻结 |',
        '| 基率忽略 | 完成数、总任务数、错误覆盖分母与删失同时报告 |',
        '| 均值回归 | 主收益来自新的配对任务，不来自旧反例重测 |',
        '| 幸存者偏差 | 原失败和未完成保留；时间比较注明完整性与删失 |',
        '| 多处搜寻 | 报告全部预声明门槛和描述性指标，无选择显著项的检验 |',
        '| 分析自由度 | 原有多轮探索公开，V80 前冻结方法、阈值、校准和评价代码 |',
        '| 相关与因果 | 仅在固定仿真模型内比较控制干预；无实机因果外推 |',
        '| 反向因果 | 控制输入按因果时序使用过去/当前测量；真实未来事件仅离线评价 |','',
        '## 文件与复现','',
        '配置/源码冻结、全部原始 MAT、逐任务 DONE 哈希、实际 OS 退出回执、日志和独立 Python 检查均保存在当前目录。冻结结果不可覆盖；新方法或重新验证应使用新版本和新的未观察验证集。G0 冻结目录未改写。']
    (ROOT/'reports/G1控制性能修复与独立验收报告.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (ROOT/'00_从这里开始.md').write_text('\n'.join(['# G1 当前交付','','状态：`'+status+'`。','','先读 reports/G1控制性能修复与独立验收报告.md 与 G1_CURRENT_STATUS.json。','','主结论只适用于新 V80 假设模型任务和原运动控制器计时口径。额外串行全栈 1 ms、实际机械硬约束、真实电磁与热额定的限制均在报告中单列。','','原始数据在 results；逐任务校验在 DONE.json；冻结源码与参数见 evidence/acceptance_frozen.json。全部失败与历史开发成本保留。'])+'\n',encoding='utf-8')
    print(json.dumps(dict(status=status,primary_heavy_reduction_percent=d['heavy_mean_peak_reduction_percent'],primary_all_gates_pass=passed,stress_noninferiority_pass=bool(stress_no_harm),outer_runtime_pass=bool(runtime_pass),extra_serial_stack_pass=bool(lat['target_met'])),indent=2))
if __name__=='__main__':run()
