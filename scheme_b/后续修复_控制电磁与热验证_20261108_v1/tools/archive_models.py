from pathlib import Path
import json,hashlib,shutil,datetime
ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/'em/ANSYS完整归档';ARCHIVE.mkdir(exist_ok=False)
RESTORE=Path('E:/B_remaining_20261108_v1/archive_readback');RESTORE.mkdir(exist_ok=False)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
models=[]
for tag,receipt_name in [('linear','working_point_receipt.json'),('nonlinear_library','nonlinear_library_receipt.json')]:
    receipt=json.loads((ROOT/'em'/receipt_name).read_text(encoding='utf-8'))
    assert receipt['status'].startswith('CONDITIONAL_'),receipt['status']
    project=Path(receipt['project']);source=project.parent
    pending=ARCHIVE/(tag+'.pending');destination=ARCHIVE/tag
    assert pending.parent.resolve()==ARCHIVE.resolve() and destination.parent.resolve()==ARCHIVE.resolve()
    pending.mkdir();entries=[]
    for p in sorted(source.rglob('*')):
        if not p.is_file():continue
        assert not p.is_symlink()
        rel=p.relative_to(source);target=pending/rel;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,target);digest=sha(p);assert sha(target)==digest
        entries.append(dict(path=rel.as_posix(),bytes=p.stat().st_size,sha256=digest))
    (pending/'CONTENT_MANIFEST.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
    pending.rename(destination)
    restore=RESTORE/tag;shutil.copytree(destination,restore)
    for item in entries:assert sha(restore/item['path'])==item['sha256']
    expected=(receipt['points'][-1]['torque_Nm'] if tag=='linear' else receipt['mesh_points'][-1]['torque_Nm'])
    models.append(dict(tag=tag,design_id=receipt['design_id'],archive_directory=str(destination),restore_project=str(restore/project.name),source_project=str(project),archive_project=str(destination/project.name),files=len(entries),bytes=sum(e['bytes'] for e in entries),all_copied_and_restored_hashes_match=True,expected_setup='Op_Q80' if tag=='linear' else 'NL_Q80_L3',expected_torque_Nm=expected))
report=dict(status='FULL_PROJECT_AND_RESULT_COPIES_HASH_VERIFIED_REOPEN_PENDING',models=models,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(ROOT/'evidence/ansys_archive_receipt.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True,indent=2))
