from common import *
import time
folders=[p for p in WORK.iterdir() if p.is_dir() and ('inputs' in p.name or 'outputs' in p.name or p.name.startswith('matlab_api') or p.name=='timing_paired')]
files=sorted(p for folder in folders for p in folder.rglob('*') if p.is_file())
files+=sorted(p for p in (WORK/'build').iterdir() if p.is_file() and p.suffix.lower() in ['.exe','.dll'])
target=ROOT/'reports/C数值原始数据_SHA256.json';assert not target.exists();rows=[];total=0;begin=time.monotonic()
for i,p in enumerate(files,1):
 size=p.stat().st_size;rows.append(dict(path=str(p.relative_to(WORK)),bytes=size,sha256=sha(p)));total+=size
 if i%100==0 or i==len(files):
  write(ROOT/'evidence/C_raw_index_progress.json',dict(completed=i,planned=len(files),bytes=total,elapsed_s=time.monotonic()-begin));print('HASHED_C_RAW '+str(i)+'/'+str(len(files)),flush=True)
write(target,dict(status='ALL_DECLARED_C_RAW_AREAS_HASHED',utc=utc(),actual_root=str(WORK),visible_junction=str(ROOT/'results'),unique_files=len(rows),bytes=total,files=rows,
 coverage='Scientific C inputs/metadata/outputs, MATLAB production sessions, timing trials and compiled exe/dll. Electromagnetic native projects indexed separately after final solver closure. Reproduction demonstration outputs are separate packaging QA.',
 no_raw_evidence_overwritten=True))
print('C_RAW_INDEX_COMPLETE bytes='+str(total),flush=True)
