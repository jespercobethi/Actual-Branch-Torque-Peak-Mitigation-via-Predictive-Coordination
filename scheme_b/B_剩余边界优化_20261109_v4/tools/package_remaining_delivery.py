from pathlib import Path
import json,hashlib,zipfile,os,shutil,subprocess,datetime,csv
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4')
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def files(folder):
    for current,dirs,names in os.walk(folder,followlinks=False):
        dirs[:]=[d for d in dirs if not Path(current,d).is_junction() and not Path(current,d).is_symlink() and d not in ['__pycache__','.git','cache','cache_verified','zig_cache']]
        for name in names:
            p=Path(current,name)
            if name.endswith(('.lock','.semaphore','.pyc')):continue
            yield p
def zipped(path,entries):
    assert not path.exists()
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for file,name in entries:z.write(file,name)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    return dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path))
assert json.loads((root/'reports/C仿真生产后端_最终数值验收.json').read_text(encoding='utf-8'))['all96_C_process_exit_codes_zero']
# Private finalsolver alreadyclosed; allinput/outputarchives are read-only.
index=[]
for name in ['results','em','csim']:
    for p in files(work/name):index.append(dict(path=str(p.relative_to(work)),bytes=p.stat().st_size,sha256=sha(p)))
(root/'reports/原始数据与工程_SHA256索引.json').write_text(json.dumps(dict(status='ALL_NEW_RAW_WORKSPACE_FILES_HASHED',actual_root=str(work),visible_result_junction=str(root/'results'),files=index,unique_files=len(index),bytes=sum(f['bytes'] for f in index)),ensure_ascii=False,indent=2),encoding='utf-8')
print('RAW_INDEX',len(index),flush=True)
release=work/'release_closed_loop_C';release.mkdir(exist_ok=False);(release/'demo').mkdir();(release/'matlab').mkdir()
for name in ['csim','runtime','native']:
    dest=release/name;dest.mkdir()
    source=root/name
    for p in source.glob('*.c'):shutil.copy2(p,dest/p.name)
    for p in source.glob('*.h'):shutil.copy2(p,dest/p.name)
shutil.copy2(work/'csim/b4_closed_loop_verified.exe',release/'b4_closed_loop_verified.exe');shutil.copy2(work/'csim/inputs/W001.bin',release/'demo/W001_input.bin');shutil.copy2(work/'csim/inputs/W001_metadata.mat',release/'demo/W001_metadata.mat')
reader=(root/'src/+csimpost/read_output.m').read_text(encoding='utf-8').replace('function a=read_output(path)','function a=read_csim_output(path)');(release/'matlab/read_csim_output.m').write_text(reader,encoding='utf-8')
summary=next(r for r in csv.DictReader((root/'reports/csim_verified_96_summary.csv').open(encoding='utf-8-sig')) if r['case_id']=='W001')
manifest=dict(exe_sha256=sha(release/'b4_closed_loop_verified.exe'),input_sha256=sha(release/'demo/W001_input.bin'),expected_shaft_peak_Nm=float(summary['tau_peak_Nm']),case='W001',model='FrozenhypotheticalMf14state',no_MATLAB_runtime_required_for_C_executable=True,no_hardware_or_actual_rating_claim=True)
(release/'manifest_demo.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
(release/'运行W001复现.ps1').write_text('''$ErrorActionPreference='Stop'
$spec=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'manifest_demo.json') -Raw|ConvertFrom-Json
$exe=Join-Path $PSScriptRoot 'b4_closed_loop_verified.exe';$fixture=Join-Path $PSScriptRoot 'demo/W001_input.bin'
if((Get-FileHash -LiteralPath $exe).Hash.ToLowerInvariant() -ne $spec.exe_sha256){throw 'Executable hash mismatch'}
if((Get-FileHash -LiteralPath $fixture).Hash.ToLowerInvariant() -ne $spec.input_sha256){throw 'Input hash mismatch'}
$output=Join-Path $PSScriptRoot ('W001_output_'+[guid]::NewGuid().ToString('N')+'.bin')
& $exe $fixture $output
if($LASTEXITCODE -ne 0){throw 'Closed-loop simulation failed'}
$stream=[IO.File]::OpenRead($output);$reader=[IO.BinaryReader]::new($stream)
try {$magic=[Text.Encoding]::ASCII.GetString($reader.ReadBytes(8));if($magic -ne 'B4OUT001'){throw 'Output header mismatch'};$n=$reader.ReadUInt32();$null=$reader.ReadUInt32();$null=$reader.ReadUInt32();$null=$reader.ReadUInt32();$null=$stream.Seek(24+14*$n*8,[IO.SeekOrigin]::Begin);$peak=0.0;for($i=0;$i -lt 3*$n;$i++){$peak=[Math]::Max($peak,[Math]::Abs($reader.ReadDouble()))};if([Math]::Abs($peak-$spec.expected_shaft_peak_Nm) -gt .001){throw 'Peak metric differs from frozen case'};Write-Output ('VERIFIED peakNm='+$peak);Write-Output $output}finally{$reader.Dispose();$stream.Dispose()}
''',encoding='utf-8')
(release/'README_先读.md').write_text('''# 完整C闭环复现示例

运行“运行W001复现.ps1”会校验可执行文件和输入哈希，在新文件中完整重算6s的14状态模型、6000次控制和60000次PI，随后核对支路峰值。每次输出文件名唯一，保留既有结果。

这是完整闭环重算，不把旧状态/转矩/电流指令作为未来输入。规定参考、原RandStream噪声、真实外生负载/容量只在仿真器侧；控制器每次只得到当前测量、当前参考和当前收到的报告。参数是冻结研究假设，没有实物识别或真实电机额定含义。

Matlab中可addpath('matlab')，用read_csim_output读取输出矩阵，加载demo/W001_metadata.mat取得cfg/cache。二进制内的QP与周期耗时随运行变化，不用整个输出文件SHA断言数值重现；主信号和峰值有独立对照。

完整96任务的正式数值数据在方案目录results/csim_numeric_v2；在方案src目录addpath并setup_g1后调用load_csim_signals('Q001')。大体量原始输入/输出及工程在明示的E盘工作区，详见方案报告和SHA索引。

csim/closed_loop_simulator_verified.c与runtime/native目录保留编译源代码；编译需项目固定的Zig0.13工具链，参数O2、禁用fast-math和FPcontract。此包不是硬件实时/WCET或工程热额定证书。
''',encoding='utf-8')
check=subprocess.run(['powershell','-NoProfile','-ExecutionPolicy','Bypass','-File',str(release/'运行W001复现.ps1')],capture_output=True,text=True,timeout=60)
assert check.returncode==0,(check.stdout,check.stderr)
(root/'evidence/portable_closed_loop_demo.json').write_text(json.dumps(dict(actual_exit_code=check.returncode,stdout=check.stdout,stderr=check.stderr,manifest=manifest),ensure_ascii=False,indent=2),encoding='utf-8')
# Do notshipthefreshdemooutput as an immutableexpected binary (timingchanges).
entries=[(p,str(p.relative_to(release))) for p in files(release) if not p.name.startswith('W001_output_')]
portable=zipped(root/'完整C闭环仿真复现包_W001_20261110.zip',entries);print('PORTABLE',portable['bytes'],flush=True)
projects=[]
for name in ['dq_map','transient_v6_verified_current','transient_v7_BE_refinement','transient_v8_long_fine']:
    for p in files(work/'em'/name):projects.append((p,str(p.relative_to(work/'em'))))
projectzip=zipped(root/'条件Maxwell电机工程与最终旋转场_20261110.zip',projects);print('MAXWELL',projectzip['bytes'],flush=True)
source=[]
for name in ['src','source_g0','config','native','runtime','csim','thermal','em','tools','tests','reports','logs','evidence']:
    for p in files(root/name):source.append((p,str(p.relative_to(root))))
for p in root.iterdir():
    if p.is_file() and p.suffix in ['.md','.json']:source.append((p,p.name))
sourcezip=zipped(root/'方案B剩余边界优化_源码配置与核验证据_20261110.zip',source);print('SOURCE',sourcezip['bytes'],flush=True)
result=dict(status='DELIVERY_ARCHIVES_HASHED_AND_CRC_VERIFIED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),archives=[portable,projectzip,sourcezip],raw_index='reports/原始数据与工程_SHA256索引.json',portable_demo_actual_exit=0,large_raw_not_duplicated_in_source_archive=True)
(root/'交付包校验_20261110.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True,indent=2))
