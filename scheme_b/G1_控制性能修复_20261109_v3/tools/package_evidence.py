"""Verify raw hashes in place; archive sources and evidence index without duplicating MATs."""
from pathlib import Path
import json,hashlib,zipfile,datetime
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def run():
    status=read(ROOT/'G1_CURRENT_STATUS.json')
    archive=ROOT/'G1_控制修复与独立验收_源码证据_20261109_v3.zip'
    manifest_path=ROOT/'evidence/final_artifact_manifest.json'
    receipt_path=ROOT/'evidence/package_receipt.json'
    assert not archive.exists() and not manifest_path.exists() and not receipt_path.exists()
    assert not list((ROOT/'results').rglob('*.partial.mat'))
    active=read(ROOT/'config/validation_stage.json')['algorithm_manifest']
    for relative in [active,'evidence/acceptance_frozen.json','evidence/calibration_frozen.json']:
        for row in read(ROOT/relative)['files']:assert sha(ROOT/row['path'])==row['sha256'],row['path']
    g0=ROOT.parent/'G0_软件与证据修复_20261105_v1';certificate=g0/'G0_ACCEPTANCE_DONE.json'
    g=read(certificate);g0_checked=0
    for rel,digest in g['accepted_artifact_hashes'].items():assert sha(g0/rel)==digest;g0_checked+=1
    for rel,digest in g['accepted_run_evidence_hashes'].items():assert sha(Path(g['run_root'])/rel)==digest;g0_checked+=1
    excluded={'evidence/final_artifact_manifest.json','evidence/package_receipt.json','evidence/evidence_package_process.json','logs/evidence_package.log'}
    files=[];raw_count=0;raw_bytes=0
    for path in sorted(ROOT.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts or path.suffix.lower()=='.zip':continue
        rel=path.relative_to(ROOT).as_posix()
        if rel in excluded:continue
        digest=sha(path)
        if path.suffix=='.mat' and rel.startswith('results/'):
            done=read(path.with_suffix('.DONE.json'))
            assert digest==done.get('sha256',done.get('mat_sha256')),rel
            raw_count+=1;raw_bytes+=path.stat().st_size
        files.append(dict(path=rel,bytes=path.stat().st_size,sha256=digest,archived=path.suffix!='.mat'))
    manifest=dict(status='FINAL_LOCAL_ARTIFACT_INVENTORY_HASHED',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        acceptance_status=status['status'],raw_mat_files=raw_count,raw_mat_bytes=raw_bytes,
        raw_not_duplicated_in_archive=True,complete_raw_location='results/',original_G0_accepted_hashes_reverified=g0_checked,
        original_G0_certificate_sha256=sha(certificate),files=files)
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    included=[ROOT/row['path'] for row in files if row['archived']]+[manifest_path]
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in included:z.write(path,path.relative_to(ROOT).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.infolist())==len(included)
        for row in files:
            if row['archived']:assert hashlib.sha256(z.read(row['path'])).hexdigest()==row['sha256'],row['path']
    receipt=dict(status='SOURCE_AND_EVIDENCE_INDEX_ARCHIVE_VERIFIED',archive=archive.name,archive_bytes=archive.stat().st_size,
        archive_sha256=sha(archive),archive_members=len(included),manifest_sha256=sha(manifest_path),
        raw_files_hash_verified_in_place=raw_count,raw_bytes_hash_verified_in_place=raw_bytes,
        original_G0_accepted_hashes_reverified=g0_checked,
        scope='ZIP contains source/config/logs/reports/CSV/DONE hashes and complete inventory. Full original MAT data remain in the local results directory; excluded from ZIP to avoid duplicating multi-GB evidence.')
    receipt_path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(receipt,ensure_ascii=True,indent=2))
if __name__=='__main__':run()
