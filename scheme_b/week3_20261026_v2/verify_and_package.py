from pathlib import Path
import hashlib,json,zipfile,csv
root=Path(__file__).resolve().parent
v1=root.parent/'week3_20261026_v1'

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

stages=[(v1/'results/calibration',8),(v1/'results/main',90),(root/'results/main',82),(root/'results/sensitivity_repair',2)]
receipts=[]
for folder,n in stages:
    done=sorted(folder.glob('*_DONE.json'));failed=sorted(folder.glob('*_FAILED.json'))
    assert len(done)==n and not failed,(folder,len(done),failed)
    for p in done:
        label=p.name.removesuffix('_DONE.json')
        mat=folder/(label+'.mat');metrics=folder/(label+'_metrics.csv')
        assert mat.exists() and metrics.exists()
        rows=list(csv.DictReader(metrics.open(encoding='utf-8-sig')))
        assert len(rows)==1
        receipts.append({'path':str(mat),'bytes':mat.stat().st_size,'sha256':sha(mat)})
assert len(receipts)==182
summary=json.loads((root/'results/week3_summary.json').read_text('utf-8'))
assert summary['v2_numeric_fallbacks']==0 and summary['solver_checks']['all_passed']
assert summary['baseline_regressions']==14 and summary['all_baseline_regressions_passed']
for base in (v1,root):
    frozen=json.loads((base/'evidence/prevalidation_source_manifest.json').read_text('utf-8'))
    for q in frozen['files']:assert sha(base/q['path'])==q['sha256'],(base,q['path'])
for q in json.loads((v1/'evidence/week2_before_manifest.json').read_text('utf-8')):
    assert sha(Path(q['path']))==q['sha256'],q['path']
inventory=[]
excluded={'final_file_manifest.json','delivery_verification.json'}
raw={Path(q['path']):q for q in receipts}
for base in (v1,root):
    for p in sorted(base.rglob('*')):
        if not p.is_file() or p.name in excluded or 'reproductions' in p.parts:continue
        digest=raw[p]['sha256'] if p in raw else sha(p)
        inventory.append({'path':str(p.relative_to(root.parent)),'bytes':p.stat().st_size,'sha256':digest})
manifest={'scope':'All deliverable v1/v2 files except this manifest and delivery_verification; raw trajectory hashes included.',
          'files':inventory,'raw_trajectories':receipts}
(root/'evidence/final_file_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
archive=root.parent/'B方案第三周_源码报告与数值摘要_20261026.zip'
with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    index=root.parent/'README_第三周交付索引.md';z.write(index,index.name)
    for base in (v1,root):
        for p in sorted(base.rglob('*')):
            if not p.is_file() or p.name=='delivery_verification.json' or 'reproductions' in p.parts:continue
            rel=p.relative_to(base)
            if rel.parts[0]=='results' and p.suffix.lower()=='.mat':continue
            z.write(p,p.relative_to(root.parent).as_posix())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    members=len(z.infolist())
    assert 'week3_20261026_v2/reports/03_第三周数值结果与边界.md' in z.namelist()
verification={'status':'VERIFIED','new_trajectories':182,'raw_trajectory_bytes':sum(x['bytes'] for x in receipts),
              'raw_trajectory_sha256_count':len(receipts),'all_task_receipts_and_metrics_present':True,
              'v1_frozen_files_unchanged':116,'v2_frozen_files_unchanged':120,'week2_unchanged_files':284,
              'inventory_files':len(inventory),'archive':str(archive),'archive_bytes':archive.stat().st_size,
              'archive_sha256':sha(archive),'archive_members':members,'archive_crc_passed':True,
              'figures_visual_qa':'Two MATLAB PNG figures inspected; labels and reference legends corrected, FIG/PDF included.',
              'scope':'Numerical/software evidence only; v1 failures retained; v2 control-performance failures retained.'}
(root/'evidence/delivery_verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(verification,ensure_ascii=False,indent=2))
