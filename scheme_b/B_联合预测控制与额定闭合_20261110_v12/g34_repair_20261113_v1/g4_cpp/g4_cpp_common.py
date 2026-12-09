"""Isolated G4 compiled-backend paths. No cache or build output on C:."""
from pathlib import Path
import os
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
D34 = HERE.parent
ROOT = D34.parent
WORK = Path('E:/B_G34_20261113_v1/g4_cpp')
EVIDENCE = ROOT / 'evidence/g34_repair_20261113_v1'
REPORTS = ROOT / 'reports/g34_repair_20261113_v1'
for name, suffix in [('TEMP','_temp'), ('TMP','_temp'),
                     ('PYTHONPYCACHEPREFIX','_temp/pycache'),
                     ('XDG_CACHE_HOME','_temp/cache'), ('MPLCONFIGDIR','_temp/mplconfig'),
                     ('ZIG_GLOBAL_CACHE_DIR','zig_global_cache'),
                     ('ZIG_LOCAL_CACHE_DIR','zig_local_cache')]:
    path=WORK/suffix
    path.mkdir(parents=True,exist_ok=True)
    os.environ[name]=str(path)
sys.path.insert(0,str(D34))
sys.path.insert(0,str(D34/'g4'))
from g34_common import sha,read,write,utc,guard


def canonical_hash(value):
    import hashlib,json
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
                                     ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()


def write_new(path,value):
    import json
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')


def source_hashes():
    return [dict(path=str(p),sha256=sha(p)) for p in sorted(HERE.glob('*'))
            if p.is_file() and p.suffix in ('.py','.cpp','.h')]
