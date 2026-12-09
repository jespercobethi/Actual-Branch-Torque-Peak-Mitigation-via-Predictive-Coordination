from pathlib import Path
import csv,json,hashlib,zipfile,shutil,numpy as np
ROOT=Path(__file__).resolve().parents[1];WORK=Path('E:/B_remaining_optimization_20261109_v4/runtime')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda rel:json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
process=read('evidence/native_runtime_verified_process.json');equivalence=read('evidence/native_runtime_replay_verified.json');assert process['actual_exit_code']==0 and equivalence['equivalence_pass']
rows=list(csv.DictReader((ROOT/'reports/native_runtime_40000_verified.csv').open(encoding='utf-8-sig')));assert len(rows)==40000
trials=[]
for trial in [1,2,3]:
    times=np.array([float(r['serial_stack_ms']) for r in rows if int(r['trial'])==trial]);assert len(times)==10000 and np.isfinite(times).all() and times.min()>=0
    ordered=np.sort(times);trials.append(dict(trial=trial,p99_ms=float(ordered[9899]),maximum_ms=float(times.max()),first_period_ms=float(times[0]),second_instance_first_period_ms=float(times[6000]),pass_=bool(ordered[9899]<=.8 and times.max()<=1)))
all_times=np.array([float(r['serial_stack_ms']) for r in rows if int(r['trial'])>0]);ordered=np.sort(all_times)
result=dict(status='STANDALONE_C_RUNTIME_EQUIVALENCE_AND_FIRST_PERIOD_INCLUSIVE_TIMING_PASS' if all(t['pass_'] for t in trials) else 'STANDALONE_C_RUNTIME_TIMING_TARGET_FAIL',
    backend='WINDOWS_FIXED_MEMORY_C_REPLAY_PROTOTYPE',same_frozen_control_equations=True,controller_or_monitor_gains_changed=False,
    trials=trials,measured_periods=30000,p99_ms=float(ordered[29699]),maximum_ms=float(all_times.max()),mean_ms=float(all_times.mean()),first_periods_excluded=0,outliers_removed=0,
    numeric_diagnostics_consumed_in_all_trials=True,gateways_noinline=True,compiler_memory_barrier=True,priority_or_affinity_changes=False,
    equivalence=equivalence,hardware_WCET_certified=False,MATLAB_producer_exit_failure_relabelled=False,
    limitations=['Replay inputs are frozen hypothetical MATLAB sensor/actuator traces','Numerical plantODE and physical ADC/PWM/bus hardware are outside the timer','Single-thread serial prototype; concurrency/interrupt behavior unverified','This exported backend does not repair the nativeMATLAB producer exit defect'])
(ROOT/'reports/native_runtime_acceptance.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
release=WORK/'release';release.mkdir(exist_ok=False)
for rel in ['runtime/controller_runtime.c','runtime/mex.h','runtime/runtime_api.h','native/handoff_controller_mex.c','native/handoff_current_mex.c','native/handoff_layout.h','native/qp_core.h','native/monitor_mex.c','config/handoff_layout.json','config/monitor_config.json']:
    dst=release/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/rel,dst)
for source,name in [('b4_controller_replay_verified.exe','b4_controller_replay.exe'),('b4_controller_runtime_verified.dll','b4_controller_runtime.dll'),('runtime_fixture.bin','runtime_fixture.bin')]:shutil.copy2(WORK/source,release/name)
shutil.copy2(ROOT/'reports/native_runtime_acceptance.json',release/'runtime_acceptance.json')
readme=f'''# 三电机固定内存C运行原型

本机3组固定试验共30000个1ms控制栈周期：p99={result['p99_ms']:.6f}ms，最大={result['maximum_ms']:.6f}ms。每个新实例的首周期均计入，全部原始计时保存在方案目录reports/native_runtime_40000_verified.csv。

回放包含原控制器、新因果监测预测器和十次按时间顺序执行的本地电流PI，以及原物理母线限幅。固定模型矩阵与文件读取在计时外。控制方程和参数保持冻结；10000次外环、100000次电流环回放与MATLAB保存值比较，误差见runtime_acceptance.json。全部数值诊断在每个试验中计算，编译屏障、noinline与计时外的volatile校验阻止计算被优化器删去。

这是Windows单线程回放原型。MATLAB生产退出仍有失败记录；实际ADC/PWM、并发、中断、控制闭环硬件和WCET尚未验证。不能将本结果写成原MATLAB路径或实机实时性全部通过。

## 运行

解压至英文路径，例如E:/B4_native_release，在PowerShell中执行：

    ./b4_controller_replay.exe ./runtime_fixture.bin ./new_timing.csv ./new_replay.json

程序退出0表示与冻结数据的数值等价检查通过。耗时目标须对new_timing.csv另算；退出0本身不代表耗时通过。trial=0是预声明暖机，trial=1、2、3为全部保留的测时；没有删除首周期或离群值。

runtime/runtime_api.h说明原型接口与单位。调用者将状态长度初始化为0，提供512元素的状态缓冲及3元素监测状态；参数81个、传播矩阵450个，布局见config。外环只接收当前测量、原始当前角度/速度参考及已收到的能力报告；本地实际限幅只作用于电流PI输入，不传入外环。

该模型固定为三电机、五个预测节点的假设M_f，不含本轮新电磁参数回填，也不构成机械80kNm硬约束证明。复现输入、输出和SHA-256索引均附在包内。
'''
(release/'README.md').write_text(readme,encoding='utf-8')
manifest=dict(files=[dict(path=p.relative_to(release).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(release.rglob('*')) if p.is_file()])
(release/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
archive=ROOT/'独立C控制核心_等价与完整首周期计时_20261109_v4.zip';assert not archive.exists()
with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in release.rglob('*'):
        if p.is_file():z.write(p,p.relative_to(release).as_posix())
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
(ROOT/'evidence/native_runtime_release.json').write_text(json.dumps(dict(archive=archive.name,sha256=sha(archive),bytes=archive.stat().st_size,acceptance_status=result['status']),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ['status','measured_periods','p99_ms','maximum_ms','first_periods_excluded']},indent=2))
