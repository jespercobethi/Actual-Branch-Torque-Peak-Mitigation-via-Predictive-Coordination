from pathlib import Path
import json,zipfile,hashlib,datetime
out=Path(__file__).resolve().parent.parent
r=json.loads((out/'05_核验与复现/full_archive_receipt.json').read_text('utf-8'));archive=Path(r['archive']);previous=r.copy()
with zipfile.ZipFile(archive,'a',allowZip64=True,compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 assert 'ARCHIVE_GUIDE/source_inventory_final.json' not in z.namelist()
 z.write(out/'05_核验与复现/source_inventory.json','ARCHIVE_GUIDE/source_inventory_final.json')
 z.write(out/'05_核验与复现/catalog_role_refinement.json','ARCHIVE_GUIDE/catalog_role_refinement.json')
 z.writestr('ARCHIVE_GUIDE/READ_FIRST_FINAL.txt','Use source_inventory_final.json as the final catalog. The initial source_inventory.json is retained as an earlier catalog snapshot. Only role labels were refined: atomic metrics are matched to the398 primary CSV paths; held-window packets and stage1 derived row packets are explicitly classified. All3952 original source entries and hashes are unchanged. No raw simulation was rerun or rewritten.\n')
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None;members=len(z.infolist());assert members==len(set(z.namelist()))==3958
h=hashlib.sha256()
with archive.open('rb') as f:
 for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
r.update(archive_bytes=archive.stat().st_size,sha256=h.hexdigest(),archive_members=members,
 final_catalog='ARCHIVE_GUIDE/source_inventory_final.json',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
 source_entries_unchanged=True,catalog_role_labels_refined=True)
(out/'05_核验与复现/full_archive_receipt_initial.json').write_text(json.dumps(previous,ensure_ascii=False,indent=2),encoding='utf-8')
(out/'05_核验与复现/full_archive_receipt.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(r,ensure_ascii=False,indent=2))
