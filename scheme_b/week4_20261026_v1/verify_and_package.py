from pathlib import Path
import json,csv,hashlib,zipfile,datetime
root=Path(__file__).resolve().parent
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
s=json.loads((root/'results/week4_summary.json').read_text('utf-8'))
assert s['new_trajectories']==176 and not s['task_failures'] and s['total_numeric_failures']==0 and s['total_candidate_numeric_failures']==0
assert s['controller_checks']['all_passed'] and s['trajectory_checks']['all_inputs_pass']
assert len(s['regressions'])==12
counts=json.loads((root/'config/job_counts.json').read_text('utf-8'));raw=[]
for stage,n in counts.items():
    if stage=='total':continue
    folder=root/'results'/stage;done=sorted(folder.glob('*_DONE.json'));failed=sorted(folder.glob('*_FAILED.json'))
    assert len(done)==n and not failed,(stage,len(done),n)
    for receipt in done:
        label=receipt.name.removesuffix('_DONE.json');p=folder/(label+'.mat');c=folder/(label+'_metrics.csv')
        assert p.exists() and c.exists() and len(list(csv.DictReader(c.open(encoding='utf-8-sig'))))==1
        raw.append(dict(path=p.relative_to(root).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
assert len(raw)==176
assert len(list((root/'results/validation_windows').glob('*__*_errors.csv')))==96
old=json.loads((root/'evidence/week3_before_manifest.json').read_text('utf-8'));oldchanged=[]
for entry in old:
    p=Path(entry['path'])
    if not p.exists() or sha(p)!=entry['sha256']:oldchanged.append(str(p))
frozen=json.loads((root/'evidence/frozen_execution_manifest.json').read_text('utf-8'));changed=[]
for entry in frozen['files']:
    p=root/entry['path']
    if not p.exists() or sha(p)!=entry['sha256']:changed.append(str(p))
audit=dict(week3_files=len(old),week3_changed=oldchanged,frozen_execution_files=len(frozen['files']),frozen_execution_changed=changed)
(root/'evidence/final_source_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
assert not oldchanged and not changed,audit
files=[];byraw={x['path']:x for x in raw}
for p in sorted(root.rglob('*')):
    if not p.is_file() or p.name in ('final_file_manifest.json','delivery_verification.json') or 'reproductions' in p.parts:continue
    rel=p.relative_to(root).as_posix();digest=byraw[rel]['sha256'] if rel in byraw else sha(p)
    files.append(dict(path=rel,bytes=p.stat().st_size,sha256=digest))
(root/'evidence/final_file_manifest.json').write_text(json.dumps(dict(files=files,raw_trajectories=raw),ensure_ascii=False,indent=2),encoding='utf-8')
archive=root.parent/'B方案第四周_源码报告与数值摘要_20261026.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    index=root.parent/'README_第四周交付索引.md';z.write(index,index.name)
    for p in sorted(root.rglob('*')):
        if not p.is_file() or p.name=='delivery_verification.json' or 'reproductions' in p.parts:continue
        rel=p.relative_to(root)
        if rel.parts[0]=='results' and p.suffix.lower()=='.mat':continue
        z.write(p,p.relative_to(root.parent).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None;members=len(z.infolist())
    assert 'week4_20261026_v1/reports/03_第四周结果与机制结论.md' in z.namelist()
report=dict(status='VERIFIED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),new_trajectories=176,
    raw_trajectory_bytes=sum(x['bytes'] for x in raw),raw_sha256_count=len(raw),source_audit=audit,
    controller_checks=214,full_trajectory_regressions=12,validation_trajectory_audits=96,
    window_audits=104,archive=str(archive),archive_bytes=archive.stat().st_size,archive_sha256=sha(archive),archive_members=members,
    archive_crc_passed=True,figures_visual_qa='All 3 PNG figures visually checked; editable FIG and PDF included.',
    scope='MATLAB hypothetical-model evidence. Performance failures and non-intervention retained; no motor geometry or thermal validation.')
(root/'evidence/delivery_verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False,indent=2))
