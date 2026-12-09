from common import *
from storage_no_C import *
import os,subprocess,time,csv
R36='g1_reverse_repair_20261112_v36'
D36=ROOT/R36
E36=ROOT/'evidence'/R36
P36=ROOT/'reports'/R36
W36=Path(storage_config()['future_work_root'])/'B_G1_reverse_repair_20261112_v36'
OLDROUND=Path(read(ROOT/'reports/round_20261112_r1/round_result.json')['work'])

def protocol():return read(ROOT/'config/g1_v36_protocol.json')
def frozen():
 q=read(E36/'source_freeze.json')
 for r in q['files']:assert sha(r['path'])==r['sha256'],r['path']
 return q
def storage_guard():
 import shutil
 assert W36.drive.upper()=='E:' and shutil.disk_usage('E:/').free>30*2**30
 assert all(not Path(q['old']).exists() for q in storage_config()['path_mappings'])
def progress(stage,**values):
 row=dict(utc=utc(),stage=stage,**values);write(E36/'progress.json',row);print(json.dumps(row,ensure_ascii=False),flush=True)
def csv_rows(path):
 return list(csv.DictReader(Path(path).open(encoding='utf-8-sig')))
