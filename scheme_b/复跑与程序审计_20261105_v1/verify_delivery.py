from pathlib import Path
import csv,json,hashlib

base=Path(__file__).resolve().parent;run=base/'replay_week4';old=base.parent/'week4_20261026_v1'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
checks=[]
def ck(name,ok,detail):checks.append(dict(name=name,passed=bool(ok),detail=detail))
for stage,n in [('observed_baselines',8),('ablations',16),('development',24),('calibration',8),('context_development',24),('validation',96)]:
    folder=run/'results'/stage
    d=list(folder.glob('*_DONE.json'));f=list(folder.glob('*_FAILED.json'));m=list(folder.glob('*.mat'))
    ck(stage+' receipts',len(d)==n and not f and len(m)==n,dict(done=len(d),failed=len(f),mat=len(m),expected=n))
    ck(stage+' no partial',not list(folder.glob('*.partial.mat')),'partial saves checked')
for stage,n in [('calibration',8),('validation',96)]:
    folder=run/'results'/(stage+'_windows')
    ck(stage+' window artifacts',len(list(folder.glob('*.mat')))==n and len(list(folder.glob('*_errors.csv')))==n,n)
c=load(run/'results/controller_checks.json');ck('controller checks',c['all_passed'] and c['checks']==214,c)
t=load(base/'evidence/replay_trajectory_comparison.json');ck('176 trajectory signals exact',t['all_exact'] and t['trajectory_count']==176,t)
m=load(base/'evidence/replay_metric_comparison.json');ck('metric comparison',m['rows']==176 and m['mismatches']==0,{k:m[k] for k in ['rows','field_checks','mismatches']})
h=list(csv.DictReader((base/'evidence/replay_source_hash_comparison.csv').open(encoding='utf-8-sig')))
ck('frozen replay source bytes match',len(h)==131 and all(x['byte_equal']=='True' for x in h),len(h))
for file in ['week3_margin.json','context_calibration.json']:
    ck(file+' reused unchanged',(old/'config'/file).read_bytes()==(run/'config'/file).read_bytes(),'byte equality')
manifest=load(old/'evidence/frozen_execution_manifest.json')['files'];mismatch=[];checked=0
for item in manifest:
    path=item['path']
    if not path.startswith(('matlab/','vendor/','dependency/')):continue
    checked+=1;p=old/path
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:mismatch.append(path)
ck('original source matches prevalidation freeze',not mismatch,dict(checked=checked,mismatch=mismatch))
r=load(base/'ansys_check/ascii_readback.json')
ck('ANSYS empty-shell readback',r['status']=='READBACK_PASS' and not r['sheets'] and not r['solids'] and not r['setups'],'A working empty shell is not a motor')
report=dict(passed=sum(x['passed'] for x in checks),failed=sum(not x['passed'] for x in checks),checks=checks)
(base/'evidence/最终交付核验.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for p in sorted(base.rglob('*')):
    if not p.is_file() or p.suffix.lower() in ['.mat','.png','.pdf','.log'] or p.stat().st_size>5_000_000:continue
    if 'vendor' in p.parts or 'dependency' in p.parts or 'runner_scripts' in p.parts:continue
    if p.name=='交付文件哈希.json':continue
    files.append(dict(path=p.relative_to(base).as_posix(),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
(base/'evidence/交付文件哈希.json').write_text(json.dumps(files,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(passed=report['passed'],failed=report['failed'],failures=[x for x in checks if not x['passed']]),ensure_ascii=False))
if report['failed']:raise SystemExit(1)
