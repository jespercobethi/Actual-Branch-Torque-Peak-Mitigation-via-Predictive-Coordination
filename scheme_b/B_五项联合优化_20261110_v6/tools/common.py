from pathlib import Path
import hashlib,json,datetime,sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT.parent
OLD=BASE/'B_剩余边界优化_20261109_v4'
G1=BASE/'G1_控制性能修复_20261109_v3'
PREV=BASE/'后续修复_控制电磁与热验证_20261108_v1'
WORK=Path('E:/B_five_optimization_20261110_v6')
sys.path.insert(0,str(OLD/'tools'))
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 p.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
