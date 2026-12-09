from pathlib import Path
import json,zipfile,hashlib,shutil,datetime
out=Path(__file__).resolve().parent.parent
v=json.loads((out/'05_核验与复现/catalog_verification.json').read_text('utf-8'));assert v['status']=='VERIFIED'
scripts=out/'05_核验与复现/构建脚本';scripts.mkdir(exist_ok=True)
for p in [Path('E:/ChatGPT/第二论文/organize_b_data_20261027.py'),Path('E:/ChatGPT/第二论文/b_catalog_build_20261027/create_workbook.mjs')]:shutil.copy2(p,scripts/p.name)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
items=[]
for p in sorted(out.rglob('*')):
 if not p.is_file() or '_build' in p.relative_to(out).parts or p.parent.name=='04_完整归档' or p.name in ('catalog_delivery.json','catalog_output_manifest.json'):continue
 items.append(dict(path=p.relative_to(out).as_posix(),bytes=p.stat().st_size,sha256=sha(p)))
(out/'05_核验与复现/catalog_output_manifest.json').write_text(json.dumps(items,ensure_ascii=False,indent=2),encoding='utf-8')
target=out/'04_完整归档/B方案_整理成果与查询库_20261027.zip'
with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(out.rglob('*')):
  if not p.is_file() or '_build' in p.relative_to(out).parts or p.parent.name=='04_完整归档' or p.name=='catalog_delivery.json':continue
  z.write(p,p.relative_to(out).as_posix())
with zipfile.ZipFile(target) as z:assert z.testzip() is None;count=len(z.infolist())
report=dict(status='COMPLETED_AND_VERIFIED',date='2026-10-27',directory=str(out),new_execution_records=398,legacy_trajectory_records=400,
 physical_config_groups=258,source_files=3952,csv_files=628,distinct_csv_contents=578,csv_rows=235032,original_metric_fields=105,
 full_source_archive=json.loads((out/'05_核验与复现/full_archive_receipt.json').read_text('utf-8')),
 catalog_archive=str(target),catalog_archive_bytes=target.stat().st_size,catalog_archive_sha256=sha(target),catalog_archive_members=count,
 original_sources_changed=0,simulation_rerun=False,scope='Complete scheme-B source snapshot and tabular catalog; standalone original raw MAT retained. Original frozen documents/paths preserved, mapped in catalog.')
(out/'05_核验与复现/catalog_delivery.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:value for k,value in report.items() if k!='full_source_archive'},ensure_ascii=False,indent=2))
