from common import *
import argparse,zipfile,os,shutil,subprocess,time,numpy as np
from csim_binary import output
parser=argparse.ArgumentParser();parser.add_argument('--powershell',required=True);args=parser.parse_args();shell=Path(args.powershell);assert shell.is_file()
assert read(ROOT/'evidence/build_five_item_report_process.json')['actual_exit_code']==0
assert read(ROOT/'evidence/br_independent_projects_v3_process.json')['actual_exit_code']==0
field=read(ROOT/'em/br_independent_v3_receipt.json');assert field['status']=='PASS_THREE_INDEPENDENT_NATIVE_PROJECTS_SOLVED_CLOSED_REOPENED'
for p in field['points']:assert sha(p['project'])==p['project_sha256']
for name in ['control_source_freeze','share_v7_source_freeze','near_v8_source_freeze','weights_v9_source_freeze']:
 for item in read(ROOT/'evidence'/(name+'.json'))['files']:assert sha(item['path'])==item['sha256']
for item in read(ROOT/'evidence/preparation_parent_snapshot.json')['parents']:assert sha(item['path'])==item['sha256']
def files(folder):
 for current,dirs,names in os.walk(folder,followlinks=False):
  dirs[:]=sorted(d for d in dirs if d not in ['__pycache__','.git','zig_cache'] and not Path(current,d).is_junction() and not Path(current,d).is_symlink())
  for name in sorted(names):
   if not name.endswith(('.pyc','.lock','.semaphore')):yield Path(current,name)
def zipped(path,entries):
 assert not path.exists();part=path.with_name(path.name+'.partial');assert not part.exists();entries=list(entries)
 with zipfile.ZipFile(part,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
  for p,name in entries:archive.write(p,name.replace('\\','/'))
 with zipfile.ZipFile(part) as archive:assert archive.testzip() is None
 part.rename(path);item=dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path),entries=len(entries),CRC_verified=True);print('ARCHIVE '+path.name+' bytes='+str(item['bytes']),flush=True);return item

# Index all EM attempts, including rejected states, only after solver closure.
emfiles=list(files(WORK/'em'));index=[dict(path=str(p.relative_to(WORK)),bytes=p.stat().st_size,sha256=sha(p),status='CANONICAL_V3' if 'br_independent_v3' in p.parts else 'HISTORY_OR_REFERENCE_NOT_REAL_RATING') for p in emfiles]
write(ROOT/'reports/Maxwell全部尝试与正式工程_SHA256.json',dict(status='EM_FILES_INDEXED_AFTER_ALL_SOLVERS_CLOSED',utc=utc(),root=str(WORK),files=index,unique_files=len(index),bytes=sum(r['bytes'] for r in index),canonical_folder='em/br_independent_v3',v1_and_v2_retained_as_history=True))
release=WORK/'release_C_v6';release.mkdir(exist_ok=False)
for name in ['csim','runtime','native','demo','matlab','config']:(release/name).mkdir()
for rel in ['csim/fast_monitor_simulator.c','runtime/controller_runtime.c','runtime/mex.h','runtime/runtime_api.h','native/minimax_controller.c','native/minimax_peak.h','native/handoff_layout.h','native/qp_core.h','native/handoff_current_mex.c','native/monitor_mex.c']:shutil.copy2(ROOT/rel,release/rel)
exe=Path(read(ROOT/'config/fast_monitor_protocol.json')['exe']);shutil.copy2(exe,release/'fast_monitor.exe')
oldwork=Path('E:/B_remaining_optimization_20261109_v4/csim');shutil.copy2(oldwork/'inputs/W001.bin',release/'demo/W001_input.bin');shutil.copy2(oldwork/'inputs/W001_metadata.mat',release/'demo/W001_metadata.mat')
for name in ['read_csim_output.m','calibrated_interval.m','load_interval_coefficients.m']:shutil.copy2(ROOT/'src'/name,release/'matlab'/name)
for name in ['calibrated_interval.json','outer_interval_coefficients.mat']:shutil.copy2(ROOT/'config'/name,release/'config'/name)
compiler=read(OLD/'evidence/native_compiler.json');write(release/'config/pinned_compiler.json',compiler)
manifest=dict(exe_sha256=sha(release/'fast_monitor.exe'),input_sha256=sha(release/'demo/W001_input.bin'),expected_shaft_peak_Nm=35108.8399222726,case='W001',actor='Original frozen blade_handoff; no candidate adopted',new_statistical_units=0)
write(release/'manifest_demo.json',manifest)
launcher=(Path('E:/B_remaining_optimization_20261109_v4/release_closed_loop_C/运行W001复现.ps1')).read_text(encoding='utf-8').replace('b4_closed_loop_verified.exe','fast_monitor.exe')
(release/'运行W001复现.ps1').write_text(launcher,encoding='utf-8-sig')
(release/'README_先读.md').write_text('''# C完整仿真与经验区间读取示例

在PowerShell运行“运行W001复现.ps1”，脚本先核验输入/程序SHA，再完整重算6s、6000次控制和60000次PI，最后核对冻结峰值。输出文件名唯一。也可在命令提示符执行：`fast_monitor.exe demo\\W001_input.bin 新输出.bin`，请选择新输出名。

这是原执行器的完整C数值仿真，不是新候选或新独立样本。真实外生参数/噪声/日程只在仿真器；控制核仍仅接收当前测量/参考/收到报告。输入内没有未来真实状态/转矩/电流命令。预编译exe不依赖MATLAB运行时。

MATLAB中addpath('matlab')，a=read_csim_output('输出路径.bin')；c=load_interval_coefficients；[lo,hi]=calibrated_interval(reshape(a.monitor(k,:),3,5),a.packet(k,38),c)。原始outer_lower/upper仍是保守外包络；新窄区间另算，未替换其字段意义。初始化c应在周期外。只有原控制器获新80任务有限节点经验验证；不构成连续/概率/硬约束或真实额定。

固定Zig0.13编译参数：cc -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -I runtime csim/fast_monitor_simulator.c -o 新程序.exe。固定编译器校验信息在config/pinned_compiler.json。该包没有声称MATLAB冷初始化或硬件WCET通过。
''',encoding='utf-8')

# Compile only the staged shipped sources and compare the complete trajectory.
qa=WORK/'C_demo_build_QA';qa.mkdir(exist_ok=False);rebuilt=qa/'rebuilt.exe';env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(qa/'cache'))
command=[compiler['compiler'],'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-I',str(release/'runtime'),str(release/'csim/fast_monitor_simulator.c'),'-o',str(rebuilt)]
build=subprocess.run(command,capture_output=True,timeout=180,env=env);assert build.returncode==0,build.stderr.decode(errors='replace')
newout=qa/'W001_rebuilt.bin';p=subprocess.run([str(rebuilt),str(release/'demo/W001_input.bin'),str(newout)],capture_output=True,timeout=60);assert p.returncode==0
a=output(newout);b=output(WORK/'outputs_fast96/W001.bin');differences={}
for key in a:
 if key in ['period_ms','packet']:continue
 assert np.array_equal(np.isnan(a[key]),np.isnan(b[key]));delta=float(np.nanmax(abs(a[key]-b[key]))) if a[key].size else 0;differences[key]=delta;assert delta<1e-8,(key,delta)
keep=np.arange(a['packet'].shape[1])!=74;assert np.array_equal(a['packet'][:,keep],b['packet'][:,keep],equal_nan=True)
write(ROOT/'evidence/C_demo_source_build_QA.json',dict(status='PASS_STAGED_SOURCES_REBUILT_AND_FULL_W001_EQUIVALENT',compile_exit=0,simulation_exit=0,command=command,maximum_differences=differences,recompiled_sha256=sha(rebuilt)))
portable=zipped(ROOT/'完整C仿真与新经验区间读取示例_20261110_v6.zip',((p,str(p.relative_to(release))) for p in files(release)))
unpacked=WORK/'C_demo_unpacked_QA';unpacked.mkdir(exist_ok=False)
with zipfile.ZipFile(portable['path']) as archive:archive.extractall(unpacked)
demo=subprocess.run([str(shell),'-NoProfile','-File',str(unpacked/'运行W001复现.ps1')],capture_output=True,timeout=60)
assert demo.returncode==0 and b'VERIFIED peakNm=' in demo.stdout,(demo.returncode,demo.stdout,demo.stderr)
write(ROOT/'evidence/C_demo_unpacked_QA.json',dict(status='PASS_ACTUAL_EXTRACTED_ARCHIVE_W001',actual_exit_code=demo.returncode,stdout=demo.stdout.decode('utf-8',errors='replace'),stderr=demo.stderr.decode('utf-8',errors='replace'),archive_sha256=portable['sha256'],shell=str(shell),execution_policy_changed=False))
archives_folder=WORK/'delivery_archives';archives_folder.mkdir(exist_ok=False)
native=zipped(archives_folder/'Maxwell独立剩磁工程_三点可重开_20261110_v6.zip',((p,str(p.relative_to(WORK/'em/br_independent_v3'))) for p in files(WORK/'em/br_independent_v3')))
native['visible_project_path']=str(ROOT/'results/delivery_archives'/Path(native['path']).name)
entries=[]
for name in ['tools','src','native','runtime','csim','tests','config','em','thermal','reports','logs','evidence']:entries.extend((p,str(p.relative_to(ROOT))) for p in files(ROOT/name))
entries.extend((p,p.name) for p in ROOT.iterdir() if p.is_file() and p.suffix in ['.md','.json'])
sourcezip=zipped(ROOT/'五项优化_源代码配置与验收证据_20261110_v6.zip',entries)
result=dict(status='PASS_THREE_ARCHIVES_CRC_SHA_AND_C_SOURCE_REBUILD_UNPACKED_REPRODUCTION',utc=utc(),archives=[portable,native,sourcezip],source_rebuild_exit=0,unpacked_C_demo_exit=0,
 scientific_C_raw_index='reports/C数值原始数据_SHA256.json',native_EM_index='reports/Maxwell全部尝试与正式工程_SHA256.json',large_raw_workspace=str(WORK),large_raw_not_duplicated_in_source_zip=True,
 source_archive_is_packaging_time_snapshot_final_process_receipt_external=True,all_research_gates_closed=False)
write(ROOT/'交付校验_v6_20261110.json',result);print('FIVE_ITEM_DELIVERY_PACKAGED',flush=True)
