from pathlib import Path
import json,hashlib,datetime,sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1];BASE=ROOT.parent
PARENT=BASE/'B_五项联合优化_20261110_v6'
OLD=BASE/'B_剩余边界优化_20261109_v4'
G1=BASE/'G1_控制性能修复_20261109_v3'
PREV=BASE/'后续修复_控制电磁与热验证_20261108_v1'
WORK=Path('E:/B_commonmode_energy_model_20261110_v10')
sys.path.extend([str(PARENT/'tools'),str(OLD/'tools')])
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def write(p,value):
 p=Path(p);p.parent.mkdir(exist_ok=True,parents=True);p.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
