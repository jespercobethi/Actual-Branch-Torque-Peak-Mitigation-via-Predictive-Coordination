from pathlib import Path
import sys, json, hashlib, datetime, os
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT.parent
D34 = Path(__file__).resolve().parent
R34 = ROOT / 'reports/g34_repair_20261113_v1'
E34 = ROOT / 'evidence/g34_repair_20261113_v1'
W34 = Path('E:/B_G34_20261113_v1')
G2 = ROOT / 'g2_em_repair_20261113_v1'
P2 = ROOT / 'reports/g2_em_repair_20261113_v1'
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(2**20),b''): h.update(chunk)
    return h.hexdigest()
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def guard():
    for item in read(E34/'protected_G1_G2.json')['files']:
        assert Path(item['path']).is_file() and sha(item['path'])==item['sha256'],item['path']
    assert Path(os.environ['TEMP']).is_relative_to(W34)
    return True
def event(owner,stage,**values):
    row=dict(utc=utc(),owner=owner,stage=stage,**values)
    write(E34/('progress_'+owner+'.json'),row)
    print(json.dumps(row,ensure_ascii=False),flush=True)
