from pathlib import Path
import json,hashlib,datetime,time
root=Path(__file__).resolve().parents[1];old=root.parent/'G1_控制性能修复_20261109_v3';g0=root.parent/'G0_软件与证据修复_20261105_v1'
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    return h.hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
manifest=read(old/'evidence/final_artifact_manifest.json');certificate=read(g0/'G0_ACCEPTANCE_DONE.json');failures=[];count=total=0;start=time.time()
assert sha(g0/'G0_ACCEPTANCE_DONE.json')==manifest['original_G0_certificate_sha256']
for file in manifest['files']:
    p=old/file['path'];count+=1
    if not p.is_file():failures.append(dict(path=str(p),reason='missing'));continue
    total+=p.stat().st_size
    if sha(p)!=file['sha256']:failures.append(dict(path=str(p),reason='sha256_mismatch'))
    if count%100==0:print('ORIGINAL_EVIDENCE',count,'files',total,'bytes',flush=True)
accepted=0
for base,key in [(g0,'accepted_artifact_hashes'),(Path(certificate['run_root']),'accepted_run_evidence_hashes')]:
    for rel,digest in certificate[key].items():
        accepted+=1;p=base/rel
        if not p.is_file() or sha(p)!=digest:failures.append(dict(path=str(p),reason='G0_accepted_hash_mismatch'))
for item in read(old/'evidence/acceptance_frozen.json')['files']:
    if sha(old/item['path'])!=item['sha256']:failures.append(dict(path=item['path'],reason='G1_prefinal_source_mismatch'))
result=dict(status='PASS_ORIGINAL_G1_INVENTORY_AND_G0_ACCEPTED_HASHES_UNCHANGED' if not failures else 'FAIL_ORIGINAL_EVIDENCE_CHECK',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    original_G1_manifest_sha256=sha(old/'evidence/final_artifact_manifest.json'),original_G1_inventory_files=count,original_G1_inventory_bytes=total,
    original_G0_accepted_hashes=accepted,original_G0_certificate_sha256=sha(g0/'G0_ACCEPTANCE_DONE.json'),failures=failures,elapsed_s=time.time()-start,operation='READ_ONLY')
(root/'reports/cleanup_original_frozen_evidence_preservation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True,indent=2))
if failures:raise SystemExit(1)
