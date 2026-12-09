from common import *
import os,shutil,zipfile,subprocess,argparse,numpy as np
from b10_binary import output
parser=argparse.ArgumentParser();parser.add_argument('--powershell',required=True);args=parser.parse_args();shell=Path(args.powershell);assert shell.exists()
assert read(ROOT/'evidence/build_v10_report_process.json')['actual_exit_code']==0
assert read(ROOT/'evidence/original_preservation_v10_process.json')['actual_exit_code']==0
assert read(ROOT/'reports/production_profile_selection.json')['regular_one_ms_pass']
assert not read(ROOT/'reports/production_profile_selection.json')['cached_timer_adopted']
for item in read(ROOT/'evidence/parent_hashes.json')['files']:assert sha(item['path'])==item['sha256']
field=read(ROOT/'em/energy_holdout_receipt.json');assert field['status']=='ALL4_INDEPENDENT_FEA_POINTS_SOLVED_CLOSED_REOPENED'
for point in field['points']:assert sha(point['project'])==point['project_sha256']
def files(folder):
 for current,dirs,names in os.walk(folder,followlinks=False):
  dirs[:]=sorted(d for d in dirs if d not in ['__pycache__','.git'] and not Path(current,d).is_symlink() and not Path(current,d).is_junction())
  for name in sorted(names):
   if not name.endswith(('.pyc','.lock','.semaphore')):yield Path(current,name)
def zipped(path,entries):
 assert not path.exists();part=path.with_name(path.name+'.partial');assert not part.exists();entries=list(entries)
 with zipfile.ZipFile(part,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
  for source,name in entries:z.write(source,name.replace('\\','/'))
 with zipfile.ZipFile(part) as z:assert z.testzip() is None
 part.rename(path);v=dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path),entries=len(entries),CRC_verified=True);print('ARCHIVED '+path.name+' bytes='+str(v['bytes']),flush=True);return v
release=WORK/'delivery';release.mkdir(exist_ok=False)
for name in ['native','runtime','csim','demo','matlab']:(release/name).mkdir()
for name in ['native/handoff_controller_mex.c','native/handoff_current_mex.c','native/monitor_mex.c','native/handoff_layout.h','native/qp_core.h','native/monitor_coefficients.h','runtime/mex.h','runtime/controller_production.c','runtime/runtime_api.h','csim/merged_monitor_simulator.c']:shutil.copy2(ROOT/name,release/name)
exe=Path(read(ROOT/'config/merged_backend.json')['exe']);shutil.copy2(exe,release/'b10_regular.exe')
source=Path('E:/B_remaining_optimization_20261109_v4/csim/inputs/W001.bin');shutil.copy2(source,release/'demo/W001_input.bin');shutil.copy2(source.with_name('W001_metadata.mat'),release/'demo/W001_metadata.mat')
for name in ['read_b10_output.m','forecast_scope_status.m']:shutil.copy2(ROOT/'src'/name,release/'matlab'/name)
reference=output(WORK/'merged/W001.bin');expected=float(abs(reference['tau']).max())
write(release/'manifest_demo.json',dict(exe_sha256=sha(release/'b10_regular.exe'),input_sha256=sha(release/'demo/W001_input.bin'),expected_shaft_peak_Nm=expected,actor='Original retained actor; development candidates not adopted',new_statistical_units=0,binary_output_magic='B10OUT01'))
launcher=Path('E:/B_remaining_optimization_20261109_v4/release_closed_loop_C/运行W001复现.ps1').read_text(encoding='utf-8').replace('b4_closed_loop_verified.exe','b10_regular.exe').replace('B4OUT001','B10OUT01')
(release/'运行W001复现.ps1').write_text(launcher,encoding='utf-8-sig')
(release/'README_先读.md').write_text('''# 常规B10完整仿真示例

运行“运行W001复现.ps1”先核验程序/输入SHA，再完整重算6s、6000次控制、60000次PI，并对照峰值。输出名唯一。直接命令为`b10_regular.exe demo\\W001_input.bin 新输出.bin`，程序拒绝覆盖已有输出。

B10保留旧外包络，同时在C循环内输出新calibrated_lower/upper与domain_code，所有产品在周期结束时间戳前进入校验和。0=已知特征域内、1=确认域外、2=未知；域内不等于安全认证。MATLAB addpath('matlab')后用read_b10_output读取，forecast_scope_status聚合状态并使确认域外优先。不要把B4格式当B10。

该包使用常规B10原执行器。频率缓存候选数值等价但时序失败，未采用。新控制最好开发候选4.228%仍未过5%且未采用。这里是旧W001观察任务重算，不新增独立控制样本。

固定Zig0.13构建：cc -target x86_64-windows-gnu -O2 -fno-fast-math -ffp-contract=off -I runtime csim/merged_monitor_simulator.c -o 新程序.exe。数值核心不依赖MATLAB运行时。该包不声称冷初始化1ms、硬件WCET或真实电机/热额定通过。
''',encoding='utf-8')
qa=WORK/'delivery_QA';qa.mkdir(exist_ok=False);compiler=read(OLD/'evidence/native_compiler.json');rebuilt=qa/'rebuilt.exe'
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(qa/'cache'))
cmd=[compiler['compiler'],'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-I',str(release/'runtime'),str(release/'csim/merged_monitor_simulator.c'),'-o',str(rebuilt)]
r=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert r.returncode==0,r.stderr.decode(errors='replace')
newout=qa/'W001_rebuilt.bin';r=subprocess.run([str(rebuilt),str(release/'demo/W001_input.bin'),str(newout)],capture_output=True,timeout=60);assert r.returncode==0
a=output(newout);differences={}
for key in reference:
 if key in ['packet','period_ms']:continue
 assert np.array_equal(np.isnan(a[key]),np.isnan(reference[key]));delta=float(np.nanmax(abs(a[key]-reference[key]))) if a[key].size else 0;assert delta<1e-8,(key,delta);differences[key]=delta
mask=np.arange(78)!=74;assert np.array_equal(a['packet'][:,mask],reference['packet'][:,mask],equal_nan=True)
write(ROOT/'evidence/delivery_source_build_QA.json',dict(status='PASS_STAGED_B10_SOURCES_REBUILT_AND_ALL_W001_PRODUCTS_EQUIVALENT',compile_exit=0,simulation_exit=0,maximum_differences=differences,command=cmd))
portable=zipped(ROOT/'常规B10完整仿真_含窄区间与域标记_20261110.zip',((p,str(p.relative_to(release))) for p in files(release)))
unpack=qa/'unpacked';unpack.mkdir()
with zipfile.ZipFile(portable['path']) as z:z.extractall(unpack)
p=subprocess.run([str(shell),'-NoProfile','-File',str(unpack/'运行W001复现.ps1')],capture_output=True,timeout=60);assert p.returncode==0 and b'VERIFIED peakNm=' in p.stdout,(p.stdout,p.stderr)
write(ROOT/'evidence/delivery_unpacked_QA.json',dict(status='PASS_ACTUAL_UNPACKED_W001_REPRODUCTION',actual_exit_code=0,stdout=p.stdout.decode('utf-8',errors='replace'),stderr=p.stderr.decode('utf-8',errors='replace'),archive_sha256=portable['sha256'],execution_policy_changed=False))
archives=WORK/'archives';archives.mkdir(exist_ok=False)
native=zipped(archives/'Maxwell_4个新工况_含转矩负结果_20261110.zip',((p,str(p.relative_to(WORK/'em/energy_holdout'))) for p in files(WORK/'em/energy_holdout')))
native['visible_path']=str(ROOT/'results/archives'/Path(native['path']).name)
entries=[]
for name in ['native','runtime','csim','src','tools','tests','em','thermal','config','reports','logs','evidence']:entries.extend((p,str(p.relative_to(ROOT))) for p in files(ROOT/name))
entries.extend((p,p.name) for p in ROOT.iterdir() if p.is_file() and p.suffix in ['.md','.json'])
sourcezip=zipped(ROOT/'v10_v11源代码配置与验收证据_20261110.zip',entries)
write(ROOT/'交付校验_v10_20261110.json',dict(status='PASS_THREE_ARCHIVES_CRC_SHA_SOURCE_BUILD_AND_UNPACKED_REPRODUCTION',utc=utc(),archives=[portable,native,sourcezip],source_rebuild_exit=0,unpacked_reproduction_exit=0,raw_index='reports/原始数值与工程_SHA256.json',raw_workspace=str(WORK),source_archive_is_packaging_time_snapshot=True,final_process_receipt_external=True,all_targets_passed=False,original_frozen_evidence_preserved=True))
print('V10_DELIVERY_PACKAGED',flush=True)
