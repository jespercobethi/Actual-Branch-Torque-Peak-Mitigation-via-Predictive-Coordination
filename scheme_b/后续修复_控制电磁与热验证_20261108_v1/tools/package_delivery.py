from pathlib import Path
import json,hashlib,zipfile,datetime
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
status=json.loads((ROOT/'01_本轮缺陷状态.json').read_text(encoding='utf-8'));assert not status['all_defects_fixed'] and status['G0_pass_preserved']
target=ROOT/'方案B后续修复_源码与条件性模型证据_20261108_v1.zip';assert not target.exists()
selected=set()
suffixes={'.py','.ps1','.m','.json','.md','.csv','.txt','.yaml','.log','.aedt'}
for directory in ['source_g0','src','config','tests','tools','runtime','design','protection','benchmark','thermal','evidence','reports','logs']:
    for p in (ROOT/directory).rglob('*'):
        if p.is_file() and p.suffix.lower() in suffixes and '__pycache__' not in p.parts:selected.add(p)
for p in (ROOT/'em').iterdir():
    if p.is_file() and p.suffix.lower() in suffixes:selected.add(p)
for directory in ['linear','nonlinear_library']:
    root=ROOT/'em/ANSYS完整归档'/directory
    for p in root.iterdir():
        if p.is_file() and (p.suffix=='.aedt' or p.name=='CONTENT_MANIFEST.json'):selected.add(p)
for p in ROOT.glob('*'):
    if p.is_file() and p.suffix in {'.md','.json','.yaml'}:selected.add(p)
for p in (ROOT/'results').rglob('*'):
    if p.is_file() and p.suffix in {'.json','.csv'}:selected.add(p)
entries=[dict(path=p.relative_to(ROOT).as_posix(),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(selected)]
manifest=dict(scope='Source, declared conditional-model evidence, projects, CSV/JSON and receipts; large MAT and field-result trees are local outside this lightweight ZIP',payload_files=len(entries),large_MAT_directory=str(ROOT/'results'),complete_ANSYS_archive_directory=str(ROOT/'em/ANSYS完整归档'),all_defects_fixed=False,files=entries)
with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for item in entries:archive.write(ROOT/item['path'],item['path'])
    archive.writestr('PACKAGE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    for item in entries:assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256'],item['path']
receipt=dict(archive=target.name,sha256=sha(target),bytes=target.stat().st_size,payload_files=len(entries),zip_total_entries=len(entries)+1,crc_and_all_payload_hashes_verified=True,all_defects_fixed=False,large_raw_data_included=False,raw_data_local_paths=[str(ROOT/'results'),str(ROOT/'em/ANSYS完整归档')])
(ROOT/'交付包校验.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(receipt,ensure_ascii=True,indent=2))
