from common import *
scan=read(ROOT/'reports/实验磁盘占用盘点_20261112.json');assert not scan['allocation_errors_or_fallbacks'];G=2**30
total=sum(q['scheme_B_allocated_bytes'] for q in scan['drives']);shared=sum(q['shared_original_allocated_bytes'] for q in scan['drives']);kinds=scan['scope_file_type_totals']['scheme_B'];round_result=read(ROOT/'reports/round_20261112_r1/round_result.json')
roots=sorted([q for q in scan['roots'] if q['scope']=='scheme_B'],key=lambda q:q['allocated_bytes'],reverse=True)
lines=['# 方案B存储组成及400多GiB的来源','',f'只读盘点：UTC {scan["utc"]}；实验状态ROUND_COMPLETE，无新增实验。按Windows分配大小计，1GiB=1024³字节。','',f'当前方案B已登记目录{total/G:.3f}GiB，共享原始工程/旧论文/绘图另有{shared/G:.3f}GiB，合计{(total+shared)/G:.3f}GiB。此前421.87GiB是在上一轮前统计，本轮新增23.46GiB后约445.33GiB。软件安装与未登记个人资料不计入。','', '| 磁盘 | 方案B/GiB | 共享原始资料/GiB | 当前可用/GiB |','|---|---:|---:|---:|']
for q in scan['drives']:lines.append(f'| {q["drive"]} | {q["scheme_B_allocated_bytes"]/G:.2f} | {q["shared_original_allocated_bytes"]/G:.2f} | {q["free_bytes"]/G:.2f} |')
lines+=['','C盘0限于本轮创建的实验目录，9个源目录均已迁E且清除，没有联接。','', '| 文件类别 | 实际GiB | 占方案B比例 |','|---|---:|---:|']
for q in sorted(kinds,key=lambda q:q['allocated_bytes'],reverse=True):lines.append(f'| {q["category"]} | {q["allocated_bytes"]/G:.2f} | {100*q["allocated_bytes"]/total:.2f}% |')
data=sum(q['allocated_bytes'] for q in kinds if q['category'] in ['仿真输入输出和数值数据','压缩归档']);lines+=['',f'数值数据和压缩归档合占{100*data/total:.2f}%。主程序源代码、日志、Python环境不是空间大头。压缩包按自身占用计，没有重复把包内解压大小加进总量。','', '| 阶段 | GiB | 实际目录 |','|---|---:|---|']
for q in roots:
 if q['allocated_bytes']>.5*G:lines.append(f'| {q["label"]} | {q["allocated_bytes"]/G:.2f} | `{q["path"]}` |')
for name in ['B_joint_prediction_rating_20261110_v12','B_five_optimization_20261110_v6','B_commonmode_energy_model_20261110_v10']:
 q=next(r for r in roots if r['path'].endswith(name));lines+=['',f'**{name}的主要内部项目（已包含在上表，不再额外相加）**','', '| 子目录 | GiB | 文件数 |','|---|---:|---:|']
 for c in q['children'][:12]:lines.append(f'| {c["name"]} | {c["allocated_bytes"]/G:.2f} | {c["files"]} |')
lines+=['','**为什么6秒轨迹仍有33.46MiB**','', '原采样周期0.0001秒，6秒有60000个电流积分区间、60001个状态样本，外环6000次更新。普通全量输出按double保存：','', '| 一条轨迹的内容 | 约MiB |','|---|---:|']
groups=[('14个真实状态+14个测量通道',28*60001*8),('支路/电磁转矩、能量和功率',10*60001*8),('电压、未限幅电压、电流参考与饱和记录',21*60000*8),('80维外环诊断、多节点监测/包络与计时',141*6000*8)]
for label,size in groups:lines.append(f'| {label} | {size/2**20:.2f} |')
raw=sum(q[1] for q in groups)+24;lines+=['',f'合计{raw/2**20:.2f}MiB。96条约{96*raw/G:.2f}GiB；6个候选×96条约{6*96*raw/G:.2f}GiB；8个候选×96条约{8*96*raw/G:.2f}GiB。完整链路和保持窗口还会多保存额外数组。','', '**为何同一批任务产生多份结果**','', 'baseline与candidate各一份；不同控制参数各一份；C后端、两次MATLAB整批复跑和时延试验又保存独立输出。物理数组一致是软件复现的检查结果，这些重复输出不是新统计样本。开发淘汰候选也长期保存了全量波形，前期留存策略偏保守。','', '**最新一轮23.46GiB的拆分（包含在迁入后E盘目录中，不再另加）**','', '| 项目 | GiB |','|---|---:|']
for key,label in [('development_extension','旧主组补齐78条'),('calibration','24任务的两方法校准输出'),('inputs','120套输入及配置'),('acceptance','80+16独立验收两方法输出及诊断输入副本'),('pipeline_equivalence_v2','完整C链路96条复核'),('matlab_full_session1','MATLAB第一次96条复跑'),('matlab_full_session2','MATLAB第二次96条复跑'),('timing','12次完整链路计时')]:lines.append(f'| {label} | {round_result["allocated_by_folder_GiB"][key]:.2f} |')
lines+=['','最新一轮中，C链路与两次MATLAB回放共约10.02GiB，属于程序验证副本。C迁移只改变数据放在哪个盘，不减少全机总量；无损归档后仍保留ZIP内容，历史累计约27.81GiB压缩/去重节省已包含在当前存量里。','', '**对空间规模的判断**','', '445GiB是研究全过程留存量，不是主程序运行所需的最小数据量。保留得较多的部分是开发淘汰版本、多次回归/验收完整回放、历史打包和来源快照。主程序依赖、正式独立验证、失败反例、输入/源码/校准/回执必须分别审计；可以研究合并重复回放和精简开发留存，不能据目录大小直接删除冻结证据。','', '本次只做统计解释，没有删除、移动或恢复实验。']
(ROOT/'reports/存储占用组成与400GiB成因_20261112.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
write(ROOT/'reports/存储组成摘要_20261112.json',dict(utc=utc(),scheme_B_GiB=total/G,shared_original_GiB=shared/G,all_registered_GiB=(total+shared)/G,numerical_data_and_archives_percent=100*data/total,one_trajectory_MiB=raw/2**20,raw96_GiB=96*raw/G,raw6x96_GiB=6*96*raw/G,raw8x96_GiB=8*96*raw/G,read_only=True,no_experiments_started=True));print('STORAGE_EXPLANATION_WRITTEN scheme_GiB='+str(total/G)+' data_archive_percent='+str(100*data/total))
