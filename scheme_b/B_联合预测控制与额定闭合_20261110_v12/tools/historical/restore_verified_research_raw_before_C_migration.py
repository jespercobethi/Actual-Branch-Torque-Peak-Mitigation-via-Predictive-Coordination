from common import *
import argparse,zipfile,hashlib,shutil,os,uuid
parser=argparse.ArgumentParser(description='Restore one exact raw file from verified research archives without overwriting files.');parser.add_argument('--original',required=True);args=parser.parse_args();requested=Path(args.original).resolve();found=[]
for path in [ROOT/'evidence/rejected_raw_archive_manifest_v2.json',ROOT/'evidence/rejected_raw_archive_manifest_v25.json',ROOT/'evidence/data_cleanup_20261111_archive_manifest.json']:
 if not path.exists():continue
 for archive in read(path)['archives']:
  for item in archive.get('verified_original_entries',archive.get('entries',[])):
   original=Path(item.get('original',item.get('path'))).resolve()
   if original==requested:found.append((archive,item,path))
assert len(found)==1,'Exactly one committed archive entry must match requested original path'
archive,item,manifest=found[0];allowed=[WORK.resolve(),Path('C:/Users/xuan1/Documents/B_G1_robust_recovery_20261111_v26').resolve(),Path('C:/Users/xuan1/Documents/B_G1_full_allocation_20261111_v29').resolve()];assert requested.suffix=='.bin' and any(requested.is_relative_to(p) for p in allowed)
if requested.exists():
 assert sha(requested)==item['sha256'],'Refuse overwriting different existing file';print('ALREADY_PRESENT_EXACT_SHA256');raise SystemExit(0)
source=Path(archive['archive']);digest=archive.get('archive_sha256',archive.get('sha256'));assert sha(source)==digest
assert shutil.disk_usage(requested.anchor).free>item['bytes']+2**30,'Keep1GiBfree; restore aborted beforewriting';requested.parent.mkdir(exist_ok=True,parents=True);temporary=requested.with_name(requested.name+'.restore_'+uuid.uuid4().hex);assert not temporary.exists()
with zipfile.ZipFile(source) as z:
 assert z.getinfo(item['member']).file_size==item['bytes']
 with z.open(item['member']) as incoming,temporary.open('xb') as outgoing:shutil.copyfileobj(incoming,outgoing,2**20);outgoing.flush();os.fsync(outgoing.fileno())
assert sha(temporary)==item['sha256'] and not requested.exists();temporary.rename(requested)
write(ROOT/'evidence'/('restore_'+uuid.uuid4().hex+'.json'),dict(utc=utc(),restored=str(requested),sha256=item['sha256'],source_archive=str(source),source_manifest=str(manifest),existing_file_overwritten=False));print('RESTORED_VERIFIED '+str(requested))
