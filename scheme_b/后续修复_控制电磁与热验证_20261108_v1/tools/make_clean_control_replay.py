"""Prepare a fresh control replay without deleting data or MATLAB preferences."""
from pathlib import Path
import sys,shutil,uuid,hashlib,json
ROOT=Path(__file__).resolve().parents[1]
destination=Path(sys.argv[1]).resolve()
assert not destination.exists() and destination!=ROOT and ROOT not in destination.parents
destination.mkdir(parents=True)
for folder in ['source_g0','src','config','tests']:
    shutil.copytree(ROOT/folder,destination/folder)
for folder in ['tools','results','evidence','logs']: (destination/folder).mkdir()
prefix='E:/B_replay_'+uuid.uuid4().hex
entries=[]
for name in ['run_control_round2.ps1','run_control_extended.ps1']:
    source=ROOT/'tools'/name;text=source.read_text(encoding='utf-8-sig')
    old='E:/B_remaining_20261108_v1/matlab_prefs_'
    assert text.count(old)==1,name
    target=destination/'tools'/name
    target.write_text(text.replace(old,prefix+'/prefs_'),encoding='utf-8')
for folder in ['source_g0','src','config','tests']:
    for p in (ROOT/folder).rglob('*'):
        if p.is_file():
            q=destination/p.relative_to(ROOT)
            a=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(q.read_bytes()).hexdigest()==a
            entries.append(dict(path=p.relative_to(ROOT).as_posix(),sha256=a))
receipt=dict(status='FRESH_CONTROL_REPLAY_PREPARED_NOT_EXECUTED',directory=str(destination),numeric_source_and_config_files_verified=len(entries),only_wrapper_change='Unique ASCII preference root; no numeric/model/controller changes',preference_root=prefix,files=entries,commands=[str(destination/'tools/run_control_round2.ps1')+' -Mode development',str(destination/'tools/run_control_extended.ps1')+' -Mode development'])
(destination/'evidence/fresh_clone_receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'evidence/fresh_control_replay_preparation.json').write_text(json.dumps({k:v for k,v in receipt.items() if k!='files'},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in receipt.items() if k!='files'},ensure_ascii=True,indent=2))
