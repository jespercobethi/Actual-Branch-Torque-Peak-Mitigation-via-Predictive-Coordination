from pathlib import Path,PurePosixPath
import json,zipfile,hashlib,datetime
out=Path(__file__).resolve().parent.parent
entries=json.loads((out/'05_核验与复现/source_inventory.json').read_text('utf-8'))
target=out/'04_完整归档/B方案_全部原始资料_20261027.zip'
partial=target.with_suffix('.partial.zip')
assert not target.exists() and not partial.exists(),'Do not overwrite an existing full archive'
names=[];total=0
with zipfile.ZipFile(partial,'w',allowZip64=True) as z:
 for i,e in enumerate(entries,1):
  p=Path(e['current_path']);name=e['archive_path'];assert '..' not in PurePosixPath(name).parts and not name.startswith('/')
  assert p.stat().st_size==e['bytes'],p
  info=zipfile.ZipInfo.from_file(p,name);info.compress_type=zipfile.ZIP_STORED if p.suffix.lower() in ('.mat','.zip','.doc','.docx','.png','.pdf') else zipfile.ZIP_DEFLATED
  h=hashlib.sha256()
  with p.open('rb') as src,z.open(info,'w',force_zip64=True) as dest:
   for b in iter(lambda:src.read(4*1024*1024),b''):h.update(b);dest.write(b)
  assert h.hexdigest()==e['sha256'],('Changed during archive',p)
  names.append(name);total+=e['bytes']
  if i%250==0:print('ARCHIVED',i,'/',len(entries),'GiB',round(total/2**30,2),flush=True)
 for name in ('source_inventory.json','path_mapping.json'):
  z.write(out/'05_核验与复现'/name,'ARCHIVE_GUIDE/'+name,compress_type=zipfile.ZIP_DEFLATED)
 z.writestr('ARCHIVE_GUIDE/README.txt','Complete source archive for scheme B. Every original file is retained by path; consult source_inventory.json for SHA-256 and current/historical paths. B_weeks_1_to_4 contains the full weekly source folders, including raw MAT. legacy_400 contains the 400 frozen input trajectories. This archive does not assert that repeated executions are independent experiments. No source file was modified.\n')
assert len(names)==len(set(names))
with zipfile.ZipFile(partial) as z:
 assert z.testzip() is None
 assert len(z.infolist())==len(entries)+3
partial.rename(target)
h=hashlib.sha256()
with target.open('rb') as f:
 for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
receipt=dict(status='VERIFIED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),archive=str(target),
 archive_bytes=target.stat().st_size,sha256=h.hexdigest(),source_files=len(entries),source_bytes=total,
 source_sha256_verified_during_write=True,zip_crc_all_members_passed=True,contains_legacy_trajectories=400,contains_new_execution_trajectories=398)
(out/'05_核验与复现/full_archive_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=False,indent=2),flush=True)
