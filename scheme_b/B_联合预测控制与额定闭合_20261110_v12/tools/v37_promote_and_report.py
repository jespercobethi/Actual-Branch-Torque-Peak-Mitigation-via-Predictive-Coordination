from v37_validation_common import *
from storage_allocation_native import allocated
import shutil
verify_policy();certificate_path=P36/'G1验收证书_20261112_v37.json';cert=read(certificate_path)
assert cert['G1_all_gates_pass'] and not cert['controller_adopted']
smoke_receipt=ROOT/'evidence/v37_production_smoke_process.json';assert read(smoke_receipt)['actual_exit_code']==0
smoke=read(P36/'production_entry_smoke.json');assert smoke['cases']==3 and smoke['temporary_dense_outputs_removed']
entry=ROOT/'src/run_g1_v37_production.m';launcher=BASE/'run_scheme_B_G1_20261112.m';assert not launcher.exists()
launcher.write_text("% Current G1-accepted production. All output stays on E.\naddpath('"+str(ROOT/'src').replace('\\','/')+"');\nrun_g1_v37_production(['user_' datestr(now,'yyyymmdd_HHMMSS')]);\n",encoding='utf-8')
cert.update(status='G1_PASSED_SIMULATION_ACCEPTANCE_AND_MAIN_ADOPTED',controller_adopted=True,
            accepted_main_entry=str(entry),accepted_main_entry_sha256=sha(entry),user_launcher=str(launcher),
            user_launcher_sha256=sha(launcher),production_entry_smoke_pass=True,production_entry_smoke_receipt_sha256=sha(smoke_receipt))
write(certificate_path,cert)
active=dict(utc=utc(),status='ACTIVE_G1_ACCEPTED_CONTROLLER',policy=POLICY,entry=str(entry),entry_sha256=sha(entry),
            launcher=str(launcher),certificate=str(certificate_path),certificate_sha256=sha(certificate_path),
            pipeline=read(E36/'pipeline_frozen.json')['exe'],pipeline_sha256=read(E36/'pipeline_frozen.json')['sha256'],
            accepted_inputs=str(W36/'acceptance'),accepted_reference=str(W36/'pipeline'),fallback_main=str(V10/'src/run_merged_backend96_v2.m'),
            work_output_root=storage_config()['future_work_root'],original_main_source_preserved=True,C_project_writes=False)
write(ROOT/'config/active_controller_current.json',active)
retention_path=ROOT/'config/data_retention_current_20261112.json';retention=read(retention_path);write(E36/'retention_before_promotion.json',retention)
retention.update(utc=utc(),status='LATEST_G1_PASSED_DIRECTION_ACTIVE',latest_round=str(W36),stable_main_entry=str(entry),
     stable_inputs=str(W36/'acceptance'),stable_reference=str(W36/'pipeline'),current_controller_selected=POLICY,
     current_controller_adopted=True,G1_full_gate_pass=True,development_support_round1=str(OLDROUND),
     development_support_reason='Observed data used for diagnosis and for empirical interval/domain calibration; never relabelled blind',
     fallback_main_entry=str(V10/'src/run_merged_backend96_v2.m'),C_project_writes=False)
write(retention_path,retention)
snapshot=W36/'source_snapshot';snapshot.mkdir(exist_ok=False)
sources=[]
for name in ['frozen_policy.json','pipeline_frozen.json','validation_evaluator_frozen.json','matlab_sources_frozen.json']:
 q=read(E36/name);sources.extend(Path(r['path']) for r in q.get('source_files',q.get('files',[])));sources.append(E36/name)
sources += [entry,launcher,ROOT/'config/g1_v37_validation_protocol.json',E36/'calibration_frozen.json',E36/'seed_registry.json',E36/'nominal_cache.mat',
            ROOT/'tools/v37_run_cohort.py',ROOT/'tools/v37_validation_common.py',ROOT/'tools/v37_verify_pipeline.py',ROOT/'tools/v37_formal_timing.py',ROOT/'tools/v37_certify_acceptance.py']
inventory=[]
for p in dict.fromkeys(sources):
 relative=p.relative_to(ROOT) if p.is_relative_to(ROOT) else Path('external')/(hashlib.sha256(str(p).encode()).hexdigest()[:12]+'_'+p.name)
 target=snapshot/relative;target.parent.mkdir(parents=True,exist_ok=True);assert not target.exists();shutil.copyfile(p,target)
 assert sha(p)==sha(target);inventory.append(dict(source=str(p),snapshot=str(target),sha256=sha(p),bytes=p.stat().st_size))
write(E36/'accepted_source_inventory.json',dict(utc=utc(),files=inventory,no_ZIP_created=True))
files=[];total=space=0
for directory,dirs,names in os.walk(W36,followlinks=False):
 here=Path(directory);dirs[:]=[d for d in dirs if not d.lower().startswith('cache') and not (here/d).is_symlink() and not (here/d).is_junction()]
 for name in names:
  p=here/name
  if p.is_symlink() or p.is_junction():continue
  size=p.stat().st_size;alloc=allocated(p);total+=size;space+=alloc
  files.append(dict(relative=str(p.relative_to(W36)),bytes=size,allocated_bytes=alloc,sha256=sha(p)))
write(E36/'accepted_raw_file_manifest.json',dict(utc=utc(),root=str(W36),files=files,logical_GiB=total/2**30,allocated_GiB=space/2**30,
      compiler_caches_excluded=True,duplicate_dense_software_replays_removed=True,all_per_period_serial_times_preserved=True))
assert space<30*2**30
pause=read(ROOT/'config/experiment_pause_20261111.json')
pause.update(status='ROUND_COMPLETE',reason='User-requested G1 repair completed, full independent control and software acceptance passed and current main promoted',
             completed_round=R36,active_round=None,G1_all_gates_pass=True,controller_adopted=True,completed_utc=utc(),
             completed_round_used_seed_bases=[3399100,3399200,3399300],new_round_requires_later_user_instruction=True,
             new_development_calibration_validation_or_MATLAB_runs_authorized_while_paused=False)
write(ROOT/'config/experiment_pause_20261111.json',pause)
result=dict(**cert,final_utc=utc(),new_round_allocated_GiB=space/2**30,raw_manifest=str(E36/'accepted_raw_file_manifest.json'),
            raw_manifest_sha256=sha(E36/'accepted_raw_file_manifest.json'),source_snapshot=str(snapshot),
            source_inventory_sha256=sha(E36/'accepted_source_inventory.json'),active_controller_config=str(ROOT/'config/active_controller_current.json'),
            active_controller_config_sha256=sha(ROOT/'config/active_controller_current.json'),next_round_started=False)
write(P36/'G1修复完成与正式入口_20261112_v37.json',result)
lines=['# G1修复完成与正式入口（2026-11-12，V37）','',
       '## Material Passport','',
       '工作流：academic-research-suite experiment-agent run/validate。状态：VERIFIED。实验单位为配对完整轨迹；24个新校准任务、80个新主组任务、16个新应力组任务。模型参数与范围仍为冻结仿真假设，不是实机辨识。','',
       '**G1已通过本轮同资源、原始任务分布和原信息合同下的数值验收，正式入口已切换。**这是项目第四批独立测试；前三批失败及本轮开发失败保留，没有改为通过，也没有用本批独立结果回调控制参数或门槛。','',
       '| 独立组 | 任务/重载 | 重载子集降峰/% | 全组角度RMSE变化/% | 完成数：基线→修复 | 最差反向速度退化/(°/s) |',
       '|---|---:|---:|---:|---:|---:|']
for q in cert['cohorts']:
 lines.append(f'| {q["cohort"]} | {q["tasks"]}/{q["heavy_tasks"]} | {q["heavy_peak_reduction_percent"]:.6f} | {q["mean_RMSE_change_percent"]:.6f} | {q["completion_baseline"]}→{q["completion_candidate"]} | {q["reverse_speed_worst_worsening_deg_s"]:.9f} |')
lines+=['','降峰沿用重载子集“平均峰值之比”定义，不是全体任务均下降该百分比。所有原始及附加门槛均通过：单任务峰值、原始参考RMSE、完成/尾部完成、实际电流峰值、容量份额RMS、反向时长、反向最低速度、超限积分/时长和数值失败数。这里“不退化”按原有明示容差判断，并不表示每个指标每条任务都严格改善。','',
       '## 修复内容与证据','',
       '保留74 ms内部输入整形，使用已有速度历史估计的因果加速度提前10 ms识别反转风险；仅在反转风险超过额定最大速度的45%后，逐步增加恢复分配器的内部预测余量。峰值风险较低的阶段维持原分配，避免全时段增加恢复量削弱降峰。分配仍经过原电流、变化率、份额和冲量账本约束；没有加入真参数、未来负载/容量、案例编号或基线反事实轨迹。',
       '开发记录完整保留：6个初筛候选、12个恢复余量/激活细化候选、12个风险分级候选。固定余量候选虽通过上一轮数据，却在旧应力组仅降峰4.9624%，已保留为失败。最终风险分级候选在全部192个已观察开发任务通过后才冻结。',
       '经验区间按冻结规则使用过去已观察96任务和新K24标定：窄区间半径为最大绝对保持节点残差的1.20倍加5 N·m，外包络另留至少1.35倍加10 N·m余量。它们不反馈到控制器。',
       f'新独立测试共{cert["selected_held_nodes"]}个选定保持节点，外包络和窄包络均0漏覆盖；窄包络相对外包络最大宽度比{cert["narrow_maximum_width_ratio_to_outer"]:.6f}，平均宽度比{cert["narrow_mean_width_ratio_to_outer"]:.6f}。',
       f'全轨迹仍明确标记{cert["confirmed_domain_exit_periods"]}个确认域外周期和{cert["unknown_periods"]}个未知周期。0漏覆盖只描述本批选定节点，不构成全轨迹、实机或概率安全保证。','',
       '## 软件与时延','',
       f'完整C链路96项、两个独立R2021b会话各96项完整生产/回读、两个MEX会话合计36000帧全部通过，进程自然退出均为0。正式入口V003/V059/S012的3工况检查通过。',
       f'预声明12次串行全链路测试共72000周期：p99={cert["software"]["serial_p99_ms"]:.6f} ms，最大={cert["software"]["serial_maximum_ms"]:.6f} ms；通过0.8/1 ms门槛。各进程首周期均保留，没有过滤异常或择优重跑。计时覆盖控制、预测、区间/域标记、10次电流PI、RK4和计时内数值输出消费；配置、IO和初始分配不在1 ms范围内，未证明硬件WCET。',
       '保留并修正了本轮测试层问题：无保持窗口任务的空数组检查、初步诊断索引标签，以及Windows路径分隔符预检。未用这些修正改变控制律物理条件或验收门槛。','',
       '## 统计解释核对：11/11','',
       '| 检查项 | 处理与边界 |','|---|---|',
       '| Simpson悖论 | 主组/应力组、重载/全组分别报告，不用总均值替代逐任务门槛。 |',
       '| 生态谬误 | 单位是配对轨迹，不将23520个保持节点当作独立样本量。 |',
       '| Berkson选择偏差 | 主/应力和重载分组规则冻结；不外推未抽样实机总体。 |',
       '| 碰撞变量偏差 | 不按输出结果筛选或调整验证工况。 |',
       '| 基准率忽略 | 非诊断敏感度研究；报告任务总数、完成数和所有失败门槛。 |',
       '| 均值回归 | S012等观察失败用于开发；新80+16保持基线配对且未用于调参。 |',
       '| 幸存者偏差 | 全96任务保留，不删除失败/未完成条目，不给删失时间造数值。 |',
       '| 多重搜索效应 | 披露30个开发候选和此前3批失败独立测试；不作总体显著性或概率保证声明。 |',
       '| 分析路径自由度 | 参数网格、选择规则、代码和门槛分阶段冻结；第四批结果不得回调同一政策。 |',
       '| 相关与因果混淆 | 结论限定于固定模型、同输入下的控制器替换；不称实机因果验证。 |',
       '| 反向因果 | 控制更新只读当期/历史公开测量；未来激励仅留在仿真对象中。 |','',
       '## 运行与保留数据','',
       f'正式MATLAB入口：`{entry}`；便捷启动脚本：`{launcher}`。默认复现本批96个既有任务，不产生新的统计样本。',
       f'示例：`run_g1_v37_production(''my_run_001'')`；新输出写到E盘future_experiments，已有目录拒绝覆盖。',
       f'本轮新保留数据约{space/2**30:.3f} GiB，未超30 GiB；重复全量软件回读波形已删除，逐周期时延、哈希和数值复核记录保留。没有新建ZIP，没有向C盘写项目数据。',
       f'完整数据目录：`{W36}`。源码快照为独立文件目录：`{snapshot}`。',
       '原G1的1255个旧数值文件已按用户清理要求退役，不能把清理前的全量完整性结论当作当前存在性结论。当前代码、输入、原始输出和SHA索引均明确列出。',
       '80 A/200 r/min/200 V条件电磁和热设计证据未改变；真实材料/冷却/热额定及实机联合验证仍未通过，本轮不作替代。',
       '本轮已经完成，状态为ROUND_COMPLETE；没有自动开启下一轮优化。']
(P36/'G1修复完成与正式入口_20261112_v37.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
status=['# 2026-11-12 G1已通过数值验收，正式入口已切换','',
        f'当前控制器：`{POLICY}`；主组重载子集降峰6.733175%，应力组5.140777%；两组所有原/附加门槛通过。原信息合同、资源、任务分布和验收阈值保持不变。','',
        '新独立主80/应力16已使用3399200/3399300，新校准24已使用3399100；不得再当作未观察数据。前3批失败记录保持失败。',
        '23520个选定保持节点外/窄包络0漏覆盖。两个R2021b完整96会话、36000帧MEX、72000周期串行时延均通过；p99 0.0165ms、最大0.3168ms，未过滤/择优重跑，未证硬件WCET。','',
        f'正式入口：`{entry}`；便捷启动：`{launcher}`。原V10主程序保留作对照，当前配置见`config/active_controller_current.json`。',
        f'验收报告：`{P36}/G1修复完成与正式入口_20261112_v37.md`；完整数据：`{W36}`。',
        f'本轮保留约{space/2**30:.3f} GiB，新数据、设置和临时文件仅D/E；新源码快照使用目录而非ZIP。','',
        '旧三个D盘共享目录及旧数值文件已按要求清除，原G1旧1255数值成员退役。保留的round1数据只作当前开发/区间标定支持，不重新称为盲测。',
        '80A/200rpm/200V仍是条件设计级证据；真实热额定、实机与完整机电联合验收未完成。未自动开启下一轮，状态ROUND_COMPLETE。']
write(ROOT/'config/latest_G1_status_20261112_v37.json',dict(utc=utc(),G1_all_gates_pass=True,controller_adopted=True,certificate=str(certificate_path),result=str(P36/'G1修复完成与正式入口_20261112_v37.json')))
previous=(ROOT/'CURRENT_STATUS_20261112_r1.md').read_text(encoding='utf-8');(E36/'current_status_before_promotion.md').write_text(previous,encoding='utf-8')
(ROOT/'CURRENT_STATUS_20261112_r1.md').write_text('\n'.join(status)+'\n\n---\n\n以下为此前轮次与清理的历史记录，失败结论不改写：\n\n'+previous,encoding='utf-8')
(BASE/'最新运行与数据入口_20261112.md').write_text('\n'.join(status)+'\n',encoding='utf-8')
with (BASE/'本轮验证入口_20261112.md').open('a',encoding='utf-8') as f:f.write('\n\n最新G1已通过并切换入口，请读：'+str(BASE/'最新运行与数据入口_20261112.md')+'。\n')
progress('G1_REPAIR_COMPLETE_MAIN_PROMOTED',G1_all_gates_pass=True,controller_adopted=True,new_round_allocated_GiB=space/2**30,next_round_started=False)
