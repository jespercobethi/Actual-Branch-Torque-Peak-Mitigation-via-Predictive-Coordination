from common import *
import zipfile,hashlib,os,shutil
plan=read(ROOT/'config/data_cleanup_20261111.json');folder=Path(plan['output']);archives=[];original_bytes=archive_bytes=files_total=0
for item in plan['protected']:assert sha(item['path'])==item['sha256']
for scope in plan['archive_scopes']:
 source=Path(scope['path']).resolve();assert source.parent.parent==Path('C:/Users/xuan1/Documents').resolve() and source.name in ['robust_extension','fullalloc_extension'];files=sorted(source.glob('*.bin'));assert len(files)==scope['files']
 for part in range(0,len(files),12):
  target=folder/'archives'/f'{source.parent.name}__{source.name}_{part//12:03d}.zip';assert not target.exists();batch=files[part:part+12];entries=[]
  with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
   for p in batch:
    assert p.resolve().parent==source and not p.is_symlink();entry=dict(path=str(p),member=source.parent.name+'/'+source.name+'/'+p.name,bytes=p.stat().st_size,sha256=sha(p));z.write(p,entry['member']);entries.append(entry)
  with target.open('r+b') as f:os.fsync(f.fileno())
  with zipfile.ZipFile(target) as z:
   assert set(z.namelist())=={r['member'] for r in entries}
   for r in entries:
    h=hashlib.sha256()
    with z.open(r['member']) as f:
     for b in iter(lambda:f.read(2**20),b''):h.update(b)
    assert h.hexdigest()==r['sha256'] and z.getinfo(r['member']).file_size==r['bytes']
  record=dict(archive=str(target),sha256=sha(target),bytes=target.stat().st_size,entries=entries);archives.append(record);original_bytes+=sum(r['bytes'] for r in entries);archive_bytes+=record['bytes'];files_total+=len(entries)
  write(ROOT/'evidence/data_cleanup_20261111_archive_manifest.json',dict(utc=utc(),status='VERIFIED_PARTIAL_OR_COMPLETE',archives=archives,original_bytes=original_bytes,archive_bytes=archive_bytes,raw_files=files_total))
  for p,r in zip(batch,entries):assert p.resolve().parent==source and sha(p)==r['sha256'];p.unlink()
  print('CLEANUP_ARCHIVE_VERIFIED '+source.name+' '+str(part+len(batch))+'/'+str(len(files))+' freed='+str(original_bytes-archive_bytes),flush=True)
for item in plan['protected']:assert sha(item['path'])==item['sha256']
assert len(list(Path(plan['protected_input_directory']).glob('*.bin')))==plan['before_counts']['inputs']==96
assert len(list(Path(plan['protected_reference_directory']).glob('*.bin')))==plan['before_counts']['references']
write(ROOT/'reports/data_cleanup_20261111_receipt.json',dict(utc=utc(),status='COMPLETE_LOSSLESS_CLEANUP_PROTECTED_MAIN_UNCHANGED',raw_files=files_total,original_bytes=original_bytes,archive_bytes=archive_bytes,bytes_freed=original_bytes-archive_bytes,protected_file_count=len(plan['protected']),protected_hashes_unchanged=True,original96inputs_unchanged_count=True,original_reference_count_unchanged=True,manifest_sha256=sha(ROOT/'evidence/data_cleanup_20261111_archive_manifest.json'),archived_only_rejected_development=True,raw_removed_only_after_zip_SHA_verified=True,main_execution_smoke_pending=True))
