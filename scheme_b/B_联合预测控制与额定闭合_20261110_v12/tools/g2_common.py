from common import *
import os,time
G2ID='g2_em_repair_20261113_v1'
D2=ROOT/G2ID
E2=ROOT/'evidence'/G2ID
P2=ROOT/'reports'/G2ID
W2=Path('E:/B_G2_em_20261113_v1')

def progress(stage,**values):
 row=dict(utc=utc(),stage=stage,**values);write(E2/'progress.json',row);print(json.dumps(row,ensure_ascii=False),flush=True)

def guard_G1():
 for row in read(E2/'protected_G1.json')['files']:
  assert Path(row['path']).is_file() and sha(row['path'])==row['sha256'],row['path']
 return True

def setup_aedt():
 os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
 from ansys.aedt.core.generic.settings import settings
 settings.enable_error_handler=False
 settings.enable_global_log_file=False
 settings.enable_local_log_file=False
 from ansys.aedt.core import Maxwell2d
 return Maxwell2d
