"""Read-only classification of archives. Never deletes or extracts data."""
from common import *
from storage_no_C import *
import os,zipfile,collections,hashlib,time
start=time.monotonic();scan=read(ROOT/'reports/实验磁盘占用盘点_20261112.json');roots=[Path(q['path']) for q in scan['roots'] if q['scope']=='scheme_B'];extensions={'.zip','.7z','.rar','.gz','.bz2','.xz'};archives=[];filedb=collections.defaultdict(list);hashcache={}
def cached_sha(p):
 key=str(p)
 if key not in hashcache:hashcache[key]=sha(p)
 return hashcache[key]
for root in roots:
 for directory,dirs,names in os.walk(root,followlinks=False):
  here=Path(directory);dirs[:]=[d for d in dirs if not (here/d).is_symlink() and not (here/d).is_junction()]
  for name in names:
   p=here/name
   if p.is_symlink() or p.is_junction():continue
   size=p.stat().st_size;filedb[(name.lower(),size)].append(p)
   if p.suffix.lower() in extensions:archives.append(p)
assert len(set(map(str,archives)))==len(archives)
protected={}
for item in read(G1/'evidence/final_artifact_manifest.json')['files']:
 p=G1/item['path']
 if p.suffix.lower() in extensions:protected[str(p)]=dict(reason='OriginalG1frozeninventorymember',expected_sha256=item['sha256'])
p=ROOT/'reports/round_20261112_r1/frozen_source_and_contracts.zip';protected[str(p)]=dict(reason='Currentroundfrozen_source_package',expected_sha256=read(ROOT/'reports/round_20261112_r1/round_result.json')['source_package_sha256'])
manifest_paths=[ROOT/'evidence/rejected_raw_archive_manifest_v2.json',ROOT/'evidence/rejected_raw_archive_manifest_v25.json',ROOT/'evidence/data_cleanup_20261111_archive_manifest.json'];rawarchive={}
for manifest in manifest_paths:
 for item in read(manifest)['archives']:
  p=relocated(item['archive']);records=item.get('verified_original_entries',item.get('entries',[]));present=0
  for q in records:
   original=relocated(q.get('original',q.get('path')))
   if original.is_file() and original.stat().st_size==q['bytes'] and cached_sha(original)==q['sha256']:present+=1
  rawarchive[str(p)]=dict(manifest=str(manifest),members=len(records),members_with_verified_uncompressed_copy=present,missing_uncompressed_copy=len(records)-present,declared_archive_sha256=item.get('archive_sha256',item.get('sha256')),raw_files_are_rejected_development=True)
# Whole archive duplicates are screened by size, verified by full SHA256.
by_size=collections.defaultdict(list)
for p in archives:by_size[p.stat().st_size].append(p)
duplicate_to={}
for size,group in by_size.items():
 if len(group)<2:continue
 groups=collections.defaultdict(list)
 for p in group:groups[cached_sha(p)].append(p)
 for digest,items in groups.items():
  if len(items)>1:
   canonical=sorted(items,key=lambda p:(str(p) not in protected,str(p) not in rawarchive,str(p)))[0]
   for p in items:
    if p!=canonical and str(p) not in protected:duplicate_to[str(p)]=dict(canonical=str(canonical),sha256=digest)
rows=[]
for i,p in enumerate(sorted(archives,key=lambda q:q.stat().st_size,reverse=True),1):
 row=dict(path=str(p),bytes=p.stat().st_size,GiB=p.stat().st_size/2**30,classification='REVIEW',reason='',delete_performed=False)
 if str(p) in protected:
  row.update(classification='PROTECTED_FROZEN_EVIDENCE',reason=protected[str(p)]['reason']);row['protected_metadata']=protected[str(p)]
 elif str(p) in duplicate_to:
  row.update(classification='VERIFIED_DUPLICATE_ARCHIVE',reason='Wholearchivebyteidenticaltoanotherretainedarchive',duplicate=duplicate_to[str(p)])
 elif str(p) in rawarchive:
  q=rawarchive[str(p)];row['raw_archive']=q
  row.update(classification='UNIQUE_REJECTED_DEVELOPMENT_RAW',reason='PreviouslyverifiedrawZIP; uncompressedsourcecopieswereremoved. Deletingitdiscardsfullhistoricalwaveforms,notjustaredundantcompressioncopy.')
 else:
  if not zipfile.is_zipfile(p):row['reason']='NonZIPcontainerrequiresseparateformatcheck'
  else:
   with zipfile.ZipFile(p) as z:
    members=[m for m in z.infolist() if not m.is_dir()];row['members']=len(members);row['uncompressed_bytes']=sum(m.file_size for m in members);row['member_examples']=[m.filename for m in members[:8]]
    # Only small delivery/install/source packages are content-verified here.
    # Large historical raw bundles stay REVIEW, never assumed redundant.
    if row['uncompressed_bytes']>2**30:row['reason']='Largehistoricalbundle; noassumptionthatmembersremainelsewhere'
    elif not members:row.update(classification='VERIFIED_EMPTY_ARCHIVE',reason='Nofilemembers')
    else:
     first=members[0];relative=Path(first.filename.replace('\\','/'));candidates=[]
     if not relative.is_absolute() and '..' not in relative.parts:
      for candidate in filedb[(relative.name.lower(),first.file_size)]:
       parts=candidate.parts
       if len(parts)>=len(relative.parts) and tuple(v.lower() for v in parts[-len(relative.parts):])==tuple(v.lower() for v in relative.parts):
        base=candidate
        for _ in relative.parts:base=base.parent
        candidates.append(base)
     found=None
     for base in list(dict.fromkeys(candidates))[:40]:
      pairs=[]
      for member in members:
       r=Path(member.filename.replace('\\','/'))
       if r.is_absolute() or '..' in r.parts:pairs=[];break
       outside=base/r
       if not outside.is_file() or outside==p or outside.stat().st_size!=member.file_size:pairs=[];break
       pairs.append((member,outside))
      if len(pairs)!=len(members):continue
      exact=True
      for member,outside in pairs:
       h=hashlib.sha256()
       with z.open(member) as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
       if h.hexdigest()!=cached_sha(outside):exact=False;break
      if exact:found=base;break
     if found is not None:row.update(classification='VERIFIED_COMPLETE_UNPACKED_COPY',reason='Everyarchivememberhasbyteidenticaluncompressedcopy',verified_unpacked_root=str(found))
     else:row['reason']='Noindependentcompletebyteidenticalunpackedcopymatched'
 rows.append(row)
 if i%10==0:write(ROOT/'evidence/archive_storage_audit_progress_20261112.json',dict(utc=utc(),completed=i,planned=len(archives)));print('ARCHIVE_AUDIT '+str(i)+'/'+str(len(archives)),flush=True)
summary=collections.defaultdict(lambda:dict(archives=0,bytes=0,GiB=0.))
for row in rows:
 q=summary[row['classification']];q['archives']+=1;q['bytes']+=row['bytes'];q['GiB']=q['bytes']/2**30
report=dict(utc=utc(),status='READ_ONLY_ARCHIVE_CLASSIFICATION_COMPLETE',archive_count=len(rows),archive_bytes=sum(q['bytes'] for q in rows),archive_GiB=sum(q['bytes'] for q in rows)/2**30,summary=dict(summary),archives=rows,no_archives_deleted_or_extracted=True,large_bundles_not_content_deduplicated=True,elapsed_s=time.monotonic()-start)
write(ROOT/'reports/ZIP归档保留与清理分类_20261112.json',report)
lines=['# ZIP等归档保留与清理分类','', '只读核对，没有删除或解压新文件。原始记录C路径经迁移映射定位E盘。','', '| 类别 | 包数 | GiB |','|---|---:|---:|']
for name,q in summary.items():lines.append(f'| {name} | {q["archives"]} | {q["GiB"]:.3f} |')
lines+=['','UNIQUE_REJECTED_DEVELOPMENT_RAW表示已淘汰开发候选的唯一完整压缩轨迹；不属于主程序运行依赖，但删除会丢失历史全量波形/原始计时等，不能称为无损删除。源码、配置、输入、摘要可以支持重新计算物理轨迹，不能还原当时全部原始计时。','', '已核验重复或完整解压副本可列为清理候选；PROTECTED_FROZEN_EVIDENCE保留；REVIEW只表示尚未确认冗余。','', '| 其余包/清理候选 | GiB | 分类 | 核对结果 |','|---|---:|---|---|']
for q in rows:
 if q['classification']!='UNIQUE_REJECTED_DEVELOPMENT_RAW':lines.append(f'| `{q["path"]}` | {q["GiB"]:.4f} | {q["classification"]} | {q["reason"]} |')
(ROOT/'reports/ZIP归档保留与清理分类_20261112.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');print('ARCHIVE_STORAGE_AUDIT_COMPLETE '+json.dumps(dict(summary)),flush=True)
