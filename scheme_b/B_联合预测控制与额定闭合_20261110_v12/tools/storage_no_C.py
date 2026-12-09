"""Active storage mapping; frozen records retain their historical paths."""
from common import *

def storage_config():
 c=read(ROOT/'config/active_storage_no_C_20261111.json');assert c['status']=='NO_PROJECT_EXPERIMENTAL_WRITES_TO_C';return c

def relocated(path):
 p=Path(path);c=storage_config()
 for row in c['path_mappings']:
  old=Path(row['old'])
  if p.is_relative_to(old):return Path(row['new'])/p.relative_to(old)
 return p

def output_path(path):
 p=relocated(path).resolve();assert p.drive.upper() in ['D:','E:'],'Cdriveexperimentaloutputisprohibited';return p

def work_directory(name):
 assert name and all(ch.isalnum() or ch in '_-' for ch in name)
 p=output_path(Path(storage_config()['future_work_root'])/name);assert not p.exists();p.mkdir(parents=True);return p
