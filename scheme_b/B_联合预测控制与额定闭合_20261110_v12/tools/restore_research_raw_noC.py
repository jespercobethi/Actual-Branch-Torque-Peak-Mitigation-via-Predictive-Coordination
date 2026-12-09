from common import *
from storage_no_C import *
import argparse,zipfile,shutil,os,uuid
parser=argparse.ArgumentParser();parser.add_argument('--original',required=True);args=parser.parse_args();requested=Path(args.original);index=read(ROOT/'evidence/cleaned_raw_lookup_no_C_20261111.json')
matches=[q for q in index['entries'] if requested==Path(q['original']) or requested==Path(q['restore_destination'])];assert len(matches)==1,'Oneknownhistoricalorcurrentrawpathrequired';item=matches[0];target=output_path(item['restore_destination']);assert target.suffix=='.bin'
if target.exists():assert sha(target)==item['sha256'],'Refuseoverwritingdifferentfile';print('ALREADY_PRESENT_EXACT_SHA256 '+str(target));raise SystemExit(0)
manifest=read(item['source_manifest']);record=next(q for q in manifest['archives'] if relocated(q['archive'])==Path(item['archive']));archive=relocated(record['archive'])
if not archive.is_file():
 retention=ROOT/'config/archive_retention_20261112.json'
 if retention.is_file() and read(retention)['status']=='ALL_ENUMERATED_RESEARCH_ZIPS_REMOVED_BY_USER_REQUEST':
  raise SystemExit('RAW_ARCHIVE_REMOVED_BY_USER: 2026-11-12已按用户要求清除淘汰开发轨迹归档；此条完整原始波形/计时不可再从ZIP恢复。清理台账：'+str(retention))
 raise SystemExit('RAW_ARCHIVE_NOT_FOUND: '+str(archive))
assert sha(archive)==record.get('archive_sha256',record.get('sha256'));assert shutil.disk_usage(target.anchor).free>item['bytes']+2**30
target.parent.mkdir(exist_ok=True,parents=True);temporary=output_path(target.with_name(target.name+'.restore_'+uuid.uuid4().hex))
with zipfile.ZipFile(archive) as z:
 assert z.getinfo(item['member']).file_size==item['bytes']
 with z.open(item['member']) as src,temporary.open('xb') as dst:shutil.copyfileobj(src,dst,2**20);dst.flush();os.fsync(dst.fileno())
assert sha(temporary)==item['sha256'] and not target.exists();temporary.rename(target);write(ROOT/'evidence'/('restore_noC_'+uuid.uuid4().hex+'.json'),dict(utc=utc(),historical_path=item['original'],actual_restored_path=str(target),source_archive=str(archive),sha256=item['sha256'],C_write_performed=False));print('RESTORED_TO_NON_C_PATH '+str(target))
