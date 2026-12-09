from common import *
from storage_no_C import *
import struct,math
scan=read(ROOT/'reports/实验磁盘占用盘点_20261111.json');assert scan['experiment_state']=='USER_PAUSED' and not scan['allocation_errors_or_fallbacks'];GiB=2**30
current=Path(read(ROOT/'evidence/shortdelay_build.json')['work']);policy=read(ROOT/'reports/shortdelay_screen_decisions.json')['selected']['variant'];dev=current/'screen'/('S003__'+policy+'.bin')
baseline=Path('D:/B_fresh_calibration_20261111_v25/K001__window_cost.bin');val=WORK/'new_acceptance_v25/V003__recoverymargin_u625_m30.bin';inp=Path('D:/B_fresh_inputs_20261111_v25/V003.bin');samples={str(p):p.stat().st_size for p in [dev,baseline,val,inp]}
raw_dev=dev.stat().st_size;raw_base=baseline.stat().st_size;raw_validation=val.stat().st_size;input_size=inp.stat().st_size;pipeline_validation=raw_validation+6000*(15+15+10)*8
old_extension=78*raw_dev
calibration=24*input_size+24*(raw_base+raw_validation)
independent=96*input_size*2+96*(raw_base+raw_validation)
pipeline_min=96*pipeline_validation+12*pipeline_validation
pipeline_full=pipeline_min+192*pipeline_validation
misc_min=.25*GiB;misc_full=1.*GiB
minimum=(old_extension+calibration+independent+pipeline_min+misc_min)/GiB;full=(old_extension+calibration+independent+pipeline_full+misc_full)/GiB
stages=[dict(stage='选定候选旧主验证补齐',assumption='复用已完成S16与V039/V067，仅补78条旧任务；baseline冻结结果复用',minimum_GiB=old_extension/GiB,upper_GiB=96*raw_dev/GiB),dict(stage='新独立24校准',assumption='24输入，baseline+candidate共48条完整输出',minimum_GiB=calibration/GiB,upper_GiB=calibration/GiB+.2),dict(stage='新独立80+16验收',assumption='96新输入、96诊断校准副本、两方法192条完整输出',minimum_GiB=independent/GiB,upper_GiB=independent/GiB+.3),dict(stage='程序一致性与完整链路时延复核',assumption='96条完整链路数值复核+12时延重放；保守上限另保留两个MATLAB96任务完整复跑',minimum_GiB=pipeline_min/GiB,upper_GiB=pipeline_full/GiB),dict(stage='代码日志图表与条件设计证据复核',assumption='当前电机条件设计已完成，不重新扫电磁几何/温度/损耗图',minimum_GiB=.25,upper_GiB=1.)]
minimum=sum(q['minimum_GiB'] for q in stages);full=sum(q['upper_GiB'] for q in stages)
future=dict(utc=utc(),status='ESTIMATE_ONLY_NO_EXPERIMENT_STARTED',current_selected_observed_policy=policy,current_policy_not_yet_old96_or_unseen_accepted=True,empirical_file_samples_bytes=samples,one_6second_development_trajectory_MiB=raw_dev/2**20,one_100trajectory_batch_GiB=100*raw_dev/GiB,stages=stages,one_successful_full_round_estimate_GiB=[minimum,full],recommended_E_reserve_GiB=30,each_additional_failed_policy_full_independent_round_plus_development_GiB=[10,15],recommended_reserve_if_two_or_three_more_rounds_GiB=[50,60],C_new_experiment_allocation_GiB=0,D_new_code_reports_target_GiB_less_than=1,new_raw_and_temp_location=storage_config()['future_work_root'],assumptions=['Keepfullrawresultsandallfailedvalidationevidence.','NoN200retuningorrereplay.','NoreinstallationofMATLABorANSYS.','NomassivenewFEMgeometry-angle-temperaturestudyincluded.','Unseenseedbases3398100/3398200/3398300notopened.','Actualnumberofadditionaloptimizationroundsisunknown; cannotpromiseonepass.'])
write(ROOT/'reports/后续实验空间预算_20261111.json',future)
def g(v):return f'{v/GiB:.2f}'
scheme_total=sum(d['scheme_B_allocated_bytes'] for d in scan['drives']);shared_total=sum(d['shared_original_allocated_bytes'] for d in scan['drives']);lines=['# 暂停后的实验磁盘占用与后续空间预算','',f'状态：当前段shorter_delay_screen_v35已正常结束，实际退出码0。新增实验已按用户要求暂停；第三批独立种子未开启。盘点时刻UTC：{scan["utc"]}。以下采用GiB（1 GiB=1024³字节，Windows通常显示为GB）。','',f'已登记方案B目录合计 **{scheme_total/GiB:.2f} GiB**；共享原始工程/历史论文复现/绘图资料另有 **{shared_total/GiB:.2f} GiB**。两项合计{(scheme_total+shared_total)/GiB:.2f} GiB。未把MATLAB/ANSYS安装或其他个人文件算作实验数据。','', '| 磁盘 | 方案B登记目录 | 另列共享原始资料 | 当前可用 |','|---|---:|---:|---:|']
for d in scan['drives']:lines.append(f'| {d["drive"]} | {g(d["scheme_B_allocated_bytes"])} | {g(d["shared_original_allocated_bytes"])} | {g(d["free_bytes"])} |')
lines+=['','C盘0仅指本轮生成的实验目录：9个原目录已迁E并清除，无联接；不是C盘所有软件和个人文件总用量。D盘新增raw不再安排，仅放代码/报告；后续raw、归档和临时文件均写E。','','## 主要目录实际占用','','| 阶段/用途 | 实际占用GiB | 目录 |','|---|---:|---|']
for r in sorted([r for r in scan['roots'] if r['scope']=='scheme_B'],key=lambda q:q['allocated_bytes'],reverse=True):
 if r['allocated_bytes']>=.5*GiB:lines.append(f'| {r["label"]} | {g(r["allocated_bytes"])} | `{r["path"]}` |')
for suffix in ['B_joint_prediction_rating_20261110_v12','B_scheme_workspaces_C_to_E_20261111_v1','方案B：电机参数化设计与实际支路转矩峰值约束协调']:
 r=next(q for q in scan['roots'] if q['path'].endswith(suffix));lines+=['',f'### {suffix}内部明细','','| 子目录 | GiB | 文件数 |','|---|---:|---:|']
 for c in r['children']:
  if c['allocated_bytes']>=.05*GiB:lines.append(f'| {c["name"]} | {g(c["allocated_bytes"])} | {c["files"]} |')
lines+=['','## 文件类型分布（含共享原始工程）','','| 类型 | GiB |','|---|---:|']
for row in sorted(scan['file_type_totals'],key=lambda q:q['allocated_bytes'],reverse=True):lines.append(f'| {row["category"]} | {g(row["allocated_bytes"])} |')
lines+=['','压缩包按ZIP文件自身实际占用计入，未将包内解压大小再加一遍。真实保留的不同副本均计入。5个重解析点/链接未递归，以免重复统计；未发现分配大小查询错误。目录/MFT等共享文件系统元数据未分摊。','','## 后续还需要多少','','按目前候选继续、保留全量原始输出且一轮通过计算：','', '| 后续环节 | 预计新增GiB | 口径 |','|---|---:|---|']
for row in stages:lines.append(f'| {row["stage"]} | {row["minimum_GiB"]:.2f}–{row["upper_GiB"]:.2f} | {row["assumption"]} |')
lines += ['',f'一轮完成约 **{minimum:.1f}–{full:.1f} GiB**；建议给E盘预留 **30 GiB**。每再做一轮失败后的独立校准/验收与开发，另加约 **10–15 GiB**；如果预计还要2–3轮，建议预留 **50–60 GiB**。当前E盘可用{next(d["free_bytes"] for d in scan["drives"] if d["drive"]=="E:")/GiB:.2f} GiB，覆盖该预算。', '',f'按实测文件：一条6秒全量开发轨迹约{raw_dev/2**20:.2f} MiB；每新增100条约{100*raw_dev/GiB:.2f} GiB。现有无损ZIP大约节省25%–30%，运行时仍需保留分块压缩的临时余量。','','当前条件电机设计不需重新批量求解；若以后改几何、材料或新增完整角度/温度电磁图，必须另算场结果空间，不包含在30 GiB中。当前仅完成盘点和预算，未恢复任何实验。']
(ROOT/'reports/实验磁盘占用与后续预算_20261111.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('STORAGE_REPORT_COMPLETE one_round_GiB='+str([minimum,full])+' registered_scheme_GiB='+str(scheme_total/GiB),flush=True)
