from pathlib import Path
import json,zipfile,hashlib,os,subprocess,datetime
root=Path(__file__).resolve().parents[1];work=Path('E:/B_remaining_optimization_20261109_v4');release=work/'release_closed_loop_C'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def files(folder):
    for current,dirs,names in os.walk(folder,followlinks=False):
        dirs[:]=[d for d in dirs if not Path(current,d).is_junction() and not Path(current,d).is_symlink() and d not in ['__pycache__','.git','cache','cache_verified','zig_cache']]
        for name in names:
            if not name.endswith(('.lock','.semaphore','.pyc')):yield Path(current,name)
def zipped(path,entries):
    assert not path.exists()
    with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,name in entries:z.write(p,name)
    with zipfile.ZipFile(path) as z:assert z.testzip() is None
    return dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path))
readme=release/'README_先读.md';text=readme.read_text(encoding='utf-8');text=text.replace('运行“运行W001复现.ps1”','使用PowerShell7运行“运行W001复现.ps1”');readme.write_text(text,encoding='utf-8')
pwsh=Path('C:/Program Files/PowerShell/7/pwsh.exe');assert pwsh.exists()
check=subprocess.run([str(pwsh),'-NoProfile','-File',str(release/'运行W001复现.ps1')],capture_output=True,timeout=60)
stdout=check.stdout.decode('utf-8',errors='replace');stderr=check.stderr.decode('utf-8',errors='replace');assert check.returncode==0,(stdout,stderr)
(root/'evidence/portable_closed_loop_demo_v2.json').write_text(json.dumps(dict(actual_exit_code=0,shell='PowerShell7',stdout=stdout,stderr=stderr,global_execution_policy_changed=False,old_PS5_QA_failure_retained=True),ensure_ascii=False,indent=2),encoding='utf-8')
portable=zipped(root/'完整C闭环仿真复现包_W001_20261110.zip',[(p,str(p.relative_to(release))) for p in files(release) if not p.name.startswith('W001_output_')]);print('PORTABLE',portable['bytes'],flush=True)
projects=[]
for name in ['dq_map','transient_v6_verified_current','transient_v7_BE_refinement','transient_v8_long_fine']:
    projects.extend((p,str(p.relative_to(work/'em'))) for p in files(work/'em'/name))
projectzip=zipped(root/'条件Maxwell电机工程与最终旋转场_20261110.zip',projects);print('MAXWELL',projectzip['bytes'],flush=True)
entries=[]
for name in ['src','source_g0','config','native','runtime','csim','thermal','em','tools','tests','reports','logs','evidence']:
    entries.extend((p,str(p.relative_to(root))) for p in files(root/name))
entries.extend((p,p.name) for p in root.iterdir() if p.is_file() and p.suffix in ['.md','.json'])
sourcezip=zipped(root/'方案B剩余边界优化_源码配置与核验证据_20261110.zip',entries);print('SOURCE',sourcezip['bytes'],flush=True)
result=dict(status='DELIVERY_ARCHIVES_HASHED_AND_CRC_VERIFIED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),archives=[portable,projectzip,sourcezip],raw_index='reports/原始数据与工程_SHA256索引.json',portable_demo_actual_exit=0,portable_demo_shell='PowerShell7',large_raw_not_duplicated_in_source_archive=True)
(root/'交付包校验_20261110.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=True,indent=2))
