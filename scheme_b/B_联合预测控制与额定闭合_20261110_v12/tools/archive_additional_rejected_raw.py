"""Reversible storage migration for this run's rejected candidates only.

Every original byte is retained in independently reread ZIPs before unlinking
the uncompressed duplicate. Does not touch parent frozen/G0 evidence.
"""
from common import *
import zipfile,hashlib,os,time
assert not read(ROOT/'reports/holding_extension_decisions.json')['selected']
assert not read(ROOT/'reports/force_extension_decisions.json')['selected']
archive=WORK/'archived_rejected_v25';archive.mkdir(exist_ok=False);manifest=[];total_before=0;total_after=0
for group in ['extended_lead_extension','early_credit_extension']:
 directory=(WORK/group).resolve();assert directory.parent==WORK.resolve() and directory.name in ['extended_lead_extension','early_credit_extension']
 files=sorted(directory.glob('*.bin'));assert len(files)==(960 if group=='extended_lead_extension' else 768)
 for part in range(0,len(files),12):
  batch=files[part:part+12];target=archive/f'{group}_{part//12:03d}.zip';assert not target.exists();entries=[]
  with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
   for p in batch:
    assert p.resolve().parent==directory and p.suffix=='.bin' and not p.is_symlink();digest=sha(p);size=p.stat().st_size;member=group+'/'+p.name;z.write(p,member);entries.append(dict(original=str(p),member=member,bytes=size,sha256=digest));total_before+=size
  with target.open('r+b') as handle:os.fsync(handle.fileno())
  with zipfile.ZipFile(target,'r') as z:
   assert set(z.namelist())=={q['member'] for q in entries}
   for q in entries:
    h=hashlib.sha256()
    with z.open(q['member']) as handle:
     for b in iter(lambda:handle.read(2**20),b''):h.update(b)
    assert h.hexdigest()==q['sha256'] and z.getinfo(q['member']).file_size==q['bytes']
  record=dict(archive=str(target),archive_sha256=sha(target),archive_bytes=target.stat().st_size,verified_original_entries=entries);manifest.append(record);total_after+=target.stat().st_size
  write(ROOT/'evidence/rejected_raw_archive_manifest_v25.json',dict(utc=utc(),status='VERIFIED_ARCHIVES_PARTIAL_OR_COMPLETE',archives=manifest,total_original_bytes=total_before,total_archive_bytes=total_after,raw_bytes_retained=True,only_current_run_rejected_raw_duplicates_removed=True,parent_frozen_evidence_touched=False))
  for p,q in zip(batch,entries):
   assert p.resolve().parent==directory and sha(p)==q['sha256'];p.unlink()
  print('ARCHIVED_VERIFIED '+group+' '+str(part+len(batch))+'/'+str(len(files))+' freed='+str(total_before-total_after),flush=True)
write(ROOT/'reports/rejected_raw_storage_migration_v25.json',dict(utc=utc(),status='COMPLETE_LOSSLESS_REJECTED_RAW_STORAGE_MIGRATION',raw_files=1728,original_bytes=total_before,archive_bytes=total_after,bytes_freed=total_before-total_after,manifest_sha256=sha(ROOT/'evidence/rejected_raw_archive_manifest_v25.json'),restoration='Extract archive members intoE:/B_joint_prediction_rating_20261110_v12; paths andSHA256 listed in manifest',parent_frozen_evidence_modified=False))
