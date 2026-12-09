from round_20261112_common import *
import csv,numpy as np,ctypes,ctypes.wintypes as wt,zipfile,platform
from round_20261112_pipeline_binary_v2 import output
from v6_numeric import inputs
verify_policy()
required=['round_20261112_development','round_20261112_export_calibration','round_20261112_calibration','round_20261112_export_acceptance','round_20261112_acceptance','round_20261112_pipeline_equivalence_v2','round_20261112_full_session1','round_20261112_full_session2','round_20261112_timing','round_20261112_mex_session1_v3','round_20261112_mex_session2_v3']
assert all(completed_process(q) for q in required)
acceptance=read(RP/'acceptance_decision.json');pipeline=read(RP/'pipeline_equivalence_v2.json');timing=read(RP/'serial_timing.json');rows=list(csv.DictReader((RP/'acceptance_metrics.csv').open(encoding='utf-8-sig')))
cohorts=[];violations=[]
def mean(r,key):return float(np.mean([float(q[key]) for q in r]))
for group in ['primary','stress']:
 b={q['case_id']:q for q in rows if q['cohort']==group and q['variant']=='window_cost'};c=[q for q in rows if q['cohort']==group and q['variant']==POLICY];base=[b[q['case_id']] for q in c];heavy=[q for q in c if int(q['scenario_class'])==3];heavybase=[b[q['case_id']] for q in heavy]
 observed=[q for q in c if q['completion_confirmed_s'] and b[q['case_id']]['completion_confirmed_s']];tail=[q for q in c if q['tail_settled_confirmed_s'] and b[q['case_id']]['tail_settled_confirmed_s']]
 metrics=dict(cohort=group,tasks=len(c),heavy_tasks=len(heavy),heavy_mean_peak_baseline_Nm=mean(heavybase,'tau_peak_Nm'),heavy_mean_peak_candidate_Nm=mean(heavy,'tau_peak_Nm'),heavy_peak_reduction_percent=100*(1-mean(heavy,'tau_peak_Nm')/mean(heavybase,'tau_peak_Nm')),all_mean_peak_baseline_Nm=mean(base,'tau_peak_Nm'),all_mean_peak_candidate_Nm=mean(c,'tau_peak_Nm'),mean_raw_angle_RMSE_baseline_deg=mean(base,'angle_rmse_deg'),mean_raw_angle_RMSE_candidate_deg=mean(c,'angle_rmse_deg'),mean_RMSE_change_percent=100*(mean(c,'angle_rmse_deg')/mean(base,'angle_rmse_deg')-1),completion_baseline=sum(int(float(q['completion_observed'])) for q in base),completion_candidate=sum(int(float(q['completion_observed'])) for q in c),tail_complete_baseline=sum(int(float(q['tail_settled_observed'])) for q in base),tail_complete_candidate=sum(int(float(q['tail_settled_observed'])) for q in c),mean_first_confirmation_baseline_s=mean([b[q['case_id']] for q in observed],'completion_confirmed_s') if observed else None,mean_first_confirmation_candidate_s=mean(observed,'completion_confirmed_s') if observed else None,mean_tail_confirmation_baseline_s=mean([b[q['case_id']] for q in tail],'tail_settled_confirmed_s') if tail else None,mean_tail_confirmation_candidate_s=mean(tail,'tail_settled_confirmed_s') if tail else None,completion_time_scope='Pairedobservedtasks only; nocensoredvalueimputation')
 cohorts.append(metrics)
 for q in c:
  delta=float(b[q['case_id']]['minimum_blade_speed_deg_s'])-float(q['minimum_blade_speed_deg_s'])
  if delta>.05+1e-12:violations.append(dict(case=q['case_id'],cohort=group,baseline_minimum_blade_speed_deg_s=float(b[q['case_id']]['minimum_blade_speed_deg_s']),candidate_minimum_blade_speed_deg_s=float(q['minimum_blade_speed_deg_s']),worsening_deg_s=delta,allowed_deg_s=.05,excess_over_gate_deg_s=delta-.05))
# Audit narrow-band failures against the PRE-FROZEN empirical feature domain.
misses=[];total_nodes=0;domain_at_selected=dict(within=0,outside=0,unknown=0)
for q in pipeline['rows']:
 a=output(q['output']);b=inputs(W/'acceptance'/(q['case']+'_calibrated_input.bin'))
 for wi,start in enumerate(b['starts']):
  j=int(start)//10;code='outside' if np.any(a['domain_code'][j]==1) else 'unknown' if np.any(a['domain_code'][j]==2) else 'within';truth=a['held_tau'][[10,50,100,200,300],:,wi];outside=np.maximum(a['calibrated_lower'][j].reshape(5,3)-truth,truth-a['calibrated_upper'][j].reshape(5,3));domain_at_selected[code]+=5;total_nodes+=5
  for h in range(5):
   if outside[h].max()>1e-6:misses.append(dict(case=q['case'],start_s=float(b['t'][int(start)]),horizon_ms=[1,5,10,20,30][h],context=int(a['packet'][j,37]),scope=code,maximum_outside_Nm=float(outside[h].max())))
assert len(misses)==pipeline['narrow_uncovered_selected_nodes'];write(RP/'narrow_interval_coverage_audit.json',dict(utc=utc(),selected_nodes=total_nodes,selected_nodes_by_domain=domain_at_selected,uncovered_nodes=len(misses),uncovered_by_domain={k:sum(q['scope']==k for q in misses) for k in domain_at_selected},failures=misses,outer_union_uncovered=acceptance['uncovered_selected_held_nodes'],calibration_or_gamma_or_domain_changed_after_validation=False,finite_replay_scope_not_global_guarantee=True))
# Protect the original G0/G1 evidence, read only.
g0=BASE/'G0_软件与证据修复_20261105_v1';old=read(G1/'evidence/final_artifact_manifest.json');certificate=read(g0/'G0_ACCEPTANCE_DONE.json');integrity=[];count=0;original_bytes=0
assert sha(g0/'G0_ACCEPTANCE_DONE.json')==old['original_G0_certificate_sha256']
for item in old['files']:
 p=G1/item['path'];count+=1
 if not p.exists() or sha(p)!=item['sha256']:integrity.append(str(p))
 else:original_bytes+=p.stat().st_size
accepted_hashes=0
for base,key in [(g0,'accepted_artifact_hashes'),(Path(certificate['run_root']),'accepted_run_evidence_hashes')]:
 for rel,digest in certificate[key].items():
  accepted_hashes+=1;p=base/rel
  if not p.exists() or sha(p)!=digest:integrity.append(str(p))
assert not integrity;write(RP/'original_evidence_integrity.json',dict(utc=utc(),status='PASS_ORIGINAL_FROZEN_EVIDENCE_UNCHANGED',G1_files=count,G1_bytes=original_bytes,G0_accepted_hashes=accepted_hashes,failures=integrity,operation='READ_ONLY'))
design=read(ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json');assert all(sha(q['path'])==q['sha256'] for q in design['source_hashes'])
native_projects=0
for receipt in ['em/local_angle_validation_receipt.json','em/incremental_mesh_receipt_v2.json']:
 for q in read(ROOT/receipt)['points']:
  p=Path(q['project']);assert sha(p)==q['project_sha256'] and p.with_suffix('.aedtresults').is_dir();native_projects+=1
write(RP/'conditional_design_integrity.json',dict(utc=utc(),all_source_hashes_pass=True,native_projects_unchanged=native_projects,conditional_design_pass=design['all_design_simulation_checks_pass'],new_FEA_solves=0,real_machine_thermal_rating_pass=False))
assert all(not Path(q['old']).exists() for q in storage_config()['path_mappings'])
# Immutable source package and a full raw-file digest index for this round.
package=RP/'frozen_source_and_contracts.zip';assert not package.exists();paths=set(Path(q['path']) for q in read(EP/'frozen_policy.json')['source_files']);paths.update(Path(q['path']) for q in read(EP/'pipeline_frozen.json')['files']);paths.update((ROOT/'src/+bround20261112').glob('*.m'));paths.update(ROOT.joinpath('tools').glob('round_20261112*.py'));paths.update(ROOT.joinpath('tools').glob('round_20261112_r1*.m'))
with zipfile.ZipFile(package,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(paths,key=str):z.write(p,str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else 'external/'+sha(p)[:12]+'_'+p.name)
kernel=ctypes.WinDLL('kernel32',use_last_error=True)
class STANDARD(ctypes.Structure):_fields_=[('AllocationSize',ctypes.c_longlong),('EndOfFile',ctypes.c_longlong),('NumberOfLinks',wt.DWORD),('DeletePending',ctypes.c_ubyte),('Directory',ctypes.c_ubyte)]
kernel.CreateFileW.argtypes=[wt.LPCWSTR,wt.DWORD,wt.DWORD,ctypes.c_void_p,wt.DWORD,wt.DWORD,wt.HANDLE];kernel.CreateFileW.restype=wt.HANDLE;kernel.GetFileInformationByHandleEx.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD];kernel.CloseHandle.argtypes=[wt.HANDLE]
raw=[];allocated=logical=0;by_folder={}
for p in sorted(W.rglob('*'),key=str):
 if not p.is_file():continue
 assert not p.is_symlink() and not p.is_junction();size=p.stat().st_size;handle=kernel.CreateFileW(str(p),0,7,None,3,0,None);assert handle!=ctypes.c_void_p(-1).value
 try:info=STANDARD();assert kernel.GetFileInformationByHandleEx(handle,1,ctypes.byref(info),ctypes.sizeof(info));space=int(info.AllocationSize)
 finally:kernel.CloseHandle(handle)
 logical+=size;allocated+=space;folder=p.relative_to(W).parts[0];by_folder[folder]=by_folder.get(folder,0)+space;raw.append(dict(relative=str(p.relative_to(W)),bytes=size,allocated_bytes=space,sha256=sha(p)))
write(EP/'raw_file_manifest.json',dict(utc=utc(),root=str(W),files=raw,total_logical_bytes=logical,total_allocated_bytes=allocated));assert allocated<30*2**30
software=dict(pipeline96=pipeline['all_physics_actions_and_new_diagnostics_pass'],two_MATLAB96_sessions=all(read(RP/f'matlab_full_session{i}.json')['status'].startswith('PASS_') for i in [1,2]),MEX36000_frames=all(read(RP/f'mex_session{i}_v3.json')['status'].startswith('PASS_') for i in [1,2]),formal_serial_timing=timing['full_finite_PC_cyclic_gate_pass']);assert all(software.values())
result=dict(utc=utc(),status='ROUND_COMPLETED_G1_NOT_FULLY_PASSED',round_id=RID,policy=POLICY,round_execution_complete=True,old96_joint_pass=read(RP/'development_decision.json')['joint_pass'],new_calibration_tasks=24,new_independent_acceptance_tasks=96,G1_all_gates_pass=acceptance['trajectory_joint_pass'],cohorts=cohorts,reverse_speed_gate_failures=violations,software_checks=software,all_final_accepted_processes_exit_zero=True,harness_adapter_failures_preserved=['MEXnestedcaseJSONv1','MEXheterogeneousartifactJSONv2','Pythonpipeline78versus80diagnosticreader'],actor_or_acceptance_threshold_tuned_after_freeze=False,outer_selected_uncovered=acceptance['uncovered_selected_held_nodes'],narrow_selected_uncovered=len(misses),narrow_miss_domains={k:sum(q['scope']==k for q in misses) for k in domain_at_selected},pipeline_confirmed_domain_exit_periods=pipeline['confirmed_outside_periods'],pipeline_unknown_periods=pipeline['unknown_periods'],serial_timing=dict(samples=timing['samples'],p99_ms=timing['p99_ms'],maximum_ms=timing['maximum_ms'],gate_pass=timing['full_finite_PC_cyclic_gate_pass'],all_first_cycles=True,outliers_removed=0,hardware_WCET=False),conditional_80A_200rpm_200V_design_pass=True,real_motor_rating_pass=False,original_frozen_evidence_unchanged=True,new_C_experimental_bytes=0,round_logical_GiB=logical/2**30,round_allocated_GiB=allocated/2**30,allocated_by_folder_GiB={k:v/2**30 for k,v in by_folder.items()},within30GiB_reserve=allocated<=30*2**30,controller_adopted=False,stable_main_entry_unmodified=str(V10/'src/run_merged_backend96_v2.m'),work=str(W),reports=str(RP),raw_manifest_sha256=sha(EP/'raw_file_manifest.json'),source_package_sha256=sha(package),next_round_started=False)
write(RP/'round_result.json',result)
write(EP/'independent_split_final_disposition.json',dict(utc=utc(),status='COMPLETED_FAILED_INDEPENDENT_COHORT_RETAINED',seed_bases=PLAN['seed_bases'],policy=POLICY,all_original_performance_gates_pass=acceptance['trajectory_joint_pass'],future_reuse_only_as_explicitly_observed_data=True,cannot_relabel_as_unseen_after_tuning=True))
lines=['# 本轮验证结论与数据索引','', '## Material Passport','',f'任务：完成用户指定的一轮17–26 GiB剩余验证；政策{POLICY}，原M_f物理资源/原始任务/信息合同保持不变。','状态：本轮执行完成；G1完整门槛未通过，未采用候选，未替换稳定主程序。','', '## 独立性能结果','', '| 组别 | 配对任务 | 重载任务 | 重载降峰 | 平均角度RMSE：原基线→候选/deg | 完成率：原→候选 |','|---|---:|---:|---:|---|---|']
for q in cohorts:lines.append(f'| {q["cohort"]} | {q["tasks"]} | {q["heavy_tasks"]} | {q["heavy_peak_reduction_percent"]:.6f}% | {q["mean_raw_angle_RMSE_baseline_deg"]:.6f}→{q["mean_raw_angle_RMSE_candidate_deg"]:.6f} | {q["completion_baseline"]}/{q["tasks"]}→{q["completion_candidate"]}/{q["tasks"]} |')
lines+=['','降峰采用冻结重载子集的均值之比，不是所有任务平均或把更新/支路当新样本。24校准仅拟合诊断，不计入80+16性能样本；所有软件重放也不增加统计样本。','', '| 未通过项 | 原基线 | 候选 | 差值 | 门槛 |','|---|---:|---:|---:|---:|']
for q in violations:lines.append(f'| {q["cohort"]}/{q["case"]}最低叶片速度(°/s) | {q["baseline_minimum_blade_speed_deg_s"]:.9f} | {q["candidate_minimum_blade_speed_deg_s"]:.9f} | 恶化{q["worsening_deg_s"]:.9f} | ≤{q["allowed_deg_s"]} |')
lines+=['','主组全部门槛通过；应力组的5%降峰和其他性能门槛通过，反向速度非退化失败。原门槛未放宽，也未用独立数据回调本政策。','', '## 软件与时延','', '完整C链路96任务与原候选控制/物理信号一致；新增窄带公式、域标志经独立Python计算核对。两次R2021b会话分别96条完整生产/回读通过，子进程均0。修正版MEX两会话共36000帧通过。',f'预声明的12次串行时延试验共72000周期，p99={timing["p99_ms"]:.6f}ms，最大{timing["maximum_ms"]:.6f}ms，满足0.8/1ms门槛。包含各进程首周期，无异常值过滤；冷配置/IO/分配不算1ms通过，不构成硬件WCET证明。','', '保留并修正了测试层JSON分组、异构记录解码及78/80诊断维度适配问题；未改控制器源码/二进制、参数或性能阈值。','', '## 包络与适用范围','',f'外包络在选定保持窗口节点漏覆盖{acceptance["uncovered_selected_held_nodes"]}；窄包络漏覆盖{len(misses)}，按预冻结域分为{result["narrow_miss_domains"]}。全轨迹确认域外{pipeline["confirmed_outside_periods"]}周期，未知{pipeline["unknown_periods"]}周期。域外/未知均明确标记，未静默算作域内；不能把窄包络或全局安全判为通过。详见narrow_interval_coverage_audit.json。','', '80 A相峰值/200r/min/200V条件设计证书及13个原生Maxwell项目校核未变，没有重新求解大规模FEA。真实材料温变/退磁、冷却、实测热额定仍未验收；控制M_f与设计M_d证据保持分开。','', '## 数据与空间','',f'本轮E盘输出分配量{allocated/2**30:.3f}GiB，逻辑文件量{logical/2**30:.3f}GiB；未占C盘实验目录，未超30GiB预留。工作目录：`{W}`。','', '原始文件SHA256索引：evidence/round_20261112_r1/raw_file_manifest.json。源码/合同包：frozen_source_and_contracts.zip。原G1冻结2352文件、原G0通过7哈希均未变。', '', '本轮已经结束，没有开启下一轮搜索或独立样本。稳定入口仍为V10/src/run_merged_backend96_v2.m。']
(RP/'本轮验证结论与数据索引_20261112.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
pause=read(ROOT/'config/experiment_pause_20261111.json');pause.update(status='ROUND_COMPLETE',completed_round=RID,completed_utc=utc(),round_execution_complete=True,G1_all_gates_pass=acceptance['trajectory_joint_pass'],new_round_requires_later_user_instruction=True);write(ROOT/'config/experiment_pause_20261111.json',pause)
print('ONE_ROUND_COMPLETE G1='+str(acceptance['trajectory_joint_pass'])+' allocated_GiB='+str(allocated/2**30),flush=True)
