from pathlib import Path
import json,csv,hashlib,collections,shutil,datetime,sqlite3,re,math

ROOT=Path('D:/方案B：电机参数化设计与实际支路转矩峰值约束协调')
OLD=Path('D:/三电机设计与实际支路峰值约束')
WORK=Path('E:/ChatGPT/第二论文')
OUT=ROOT/'B方案_全量数据整理_20261027_v1'
OUT.mkdir(exist_ok=True)
for d in ('01_总台账','02_数据字典与口径','03_原始依据与报告','04_完整归档','05_核验与复现','_build'):(OUT/d).mkdir(exist_ok=True)

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def load(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def csvwrite(p,rows,fields=None):
 if fields is None:fields=list(rows[0]) if rows else []
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
def resolve(p):
 s=str(p).replace('\\','/')
 old=str(OLD).replace('\\','/')
 if s.lower().startswith(old.lower()):s=str(ROOT).replace('\\','/')+s[len(old):]
 return Path(s)

def main():
 source={}
 def add(p,scope,rel=None,expected=None):
  p=Path(p)
  if not p.is_file():raise FileNotFoundError(p)
  key=str(p.resolve())
  if key in source:
   if expected:source[key].setdefault('expected_sha256',[]).append(expected)
   return
  source[key]=dict(path=key,scope=scope,archive_path=rel or (scope+'/'+p.name),expected_sha256=([expected] if expected else []))
 for p in ROOT.rglob('*'):
  if OUT in p.parents or not p.is_file():continue
  add(p,'B_weeks_1_to_4','B_weeks_1_to_4/'+p.relative_to(ROOT).as_posix())
 for folder,scope in [('motor_design_stage1','motor_stage1'),('b_week1_review_20261024','week1_review'),('research_review_20261022','initial_research_review')]:
  for p in (WORK/folder).rglob('*'):
   if p.is_file():add(p,scope,scope+'/'+p.relative_to(WORK/folder).as_posix())
 planning=WORK/'research_workflows_20261022'
 for p in planning.rglob('*'):
  if p.is_file():add(p,'planning_context','planning_context/'+p.relative_to(planning).as_posix())
 manifest=load(WORK/'motor_design_stage1/source_trajectory_manifest.json')['source_trajectories']
 assert len(manifest)==400
 for item in manifest:add(resolve(item['path']),'legacy_400','legacy_400/'+Path(item['path']).name,item['sha256'])
 formal=Path('D:/Three motors journal/results/s6_formal_20261008_153032_765')
 for p in formal.iterdir():
  if p.is_file() and not p.name.startswith('test_s'):
   add(p,'legacy_run_metadata','legacy_run_metadata/'+p.name)
 ref=load(WORK/'motor_design_stage1/baseline_motor_reference.json')
 add(resolve(ref['source']),'reference_document','reference_document/'+Path(ref['source']).name,ref['source_sha256'])
 stages=[('W2','week2_20261025_v1','closed_loop_v1',40),('W3v1','week3_20261026_v1','calibration',8),
  ('W3v1','week3_20261026_v1','main',90),('W3v2','week3_20261026_v2','main',82),('W3v2','week3_20261026_v2','sensitivity_repair',2)]
 counts=load(ROOT/'week4_20261026_v1/config/job_counts.json')
 stages += [('W4','week4_20261026_v1',stage,n) for stage,n in counts.items() if stage!='total']
 runs=[];allkeys=set();metricsraw=[]
 for version,folder,stage,n in stages:
  fs=sorted((ROOT/folder/'results'/stage).glob('*__*_metrics.csv'));assert len(fs)==n,(version,stage,len(fs),n)
  for f in fs:
   rr=list(csv.DictReader(f.open(encoding='utf-8-sig')));assert len(rr)==1
   values=rr[0];label=f.name.removesuffix('_metrics.csv');mat=f.with_name(label+'.mat');done=f.with_name(label+'_DONE.json')
   assert mat.exists() and done.exists()
   record=dict(run_id=version+'::'+stage+'::'+label,version=version,stage=stage,label=label,case_id=values['case_id'],
    variant=values['variant'],original_split=values.get('split','week2_development'),source_csv=str(f),source_mat=str(mat),receipt=str(done))
   runs.append(record);allkeys.update(values);metricsraw.append(dict(**record,metrics=values))
 assert len(runs)==398 and len({r['run_id'] for r in runs})==398
 rawpaths={str(Path(r['source_mat']).resolve()):r['run_id'] for r in runs}
 metricpaths={str(Path(r['source_csv']).resolve()) for r in runs}
 allfiles=[];issues=[];datasets=[]
 for i,item in enumerate(source.values(),1):
  p=Path(item['path']);st=p.stat();digest=sha(p)
  mismatch=[x for x in item['expected_sha256'] if x.lower()!=digest]
  if mismatch:issues.append(dict(kind='source_hash_mismatch',path=str(p),expected=mismatch,actual=digest))
  role='supporting'
  if item['scope']=='legacy_400':role='legacy_raw_trajectory'
  elif str(p.resolve()) in rawpaths:role='new_raw_trajectory'
  elif p.suffix.lower()=='.mat' and 'windows' in str(p):role='counterfactual_windows'
  elif str(p.resolve()) in metricpaths:role='atomic_metrics'
  elif p.suffix.lower()=='.csv':role='derived_table'
  elif p.suffix.lower()=='.log':role='log'
  elif p.suffix.lower() in ('.m','.py','.ps1','.mjs'):role='code'
  elif p.suffix.lower() in ('.md','.txt','.doc','.docx'):role='document'
  elif p.suffix.lower() in ('.png','.pdf','.fig'):role='figure_or_document'
  elif p.suffix.lower()=='.zip':role='prior_archive'
  historical=str(OLD/p.relative_to(ROOT)) if ROOT in p.parents else str(p)
  entry=dict(file_id=f'FILE{i:05d}',source_scope=item['scope'],role=role,bytes=st.st_size,sha256=digest,
   current_path=str(p),historical_path=historical,archive_path=item['archive_path'],run_id=rawpaths.get(str(p.resolve()),''),
   historical_hash_status='MATCH' if item['expected_sha256'] and not mismatch else ('MISMATCH' if mismatch else 'NO_EXPECTED_HASH'))
  allfiles.append(entry)
  if p.suffix.lower()=='.csv':
   try:
    with p.open(encoding='utf-8-sig',newline='') as f:
     reader=csv.reader(f);fields=next(reader,[]);nr=sum(1 for _ in reader)
    datasets.append(dict(file_id=entry['file_id'],scope=item['scope'],role=role,rows=nr,columns=len(fields),fields=' | '.join(fields),path=str(p)))
   except Exception as e:issues.append(dict(kind='csv_read_error',path=str(p),message=str(e)))
  if i%250==0:print('INVENTORY',i,'/',len(source),flush=True)
 bypath={x['current_path']:x for x in allfiles}
 for r in runs:r['raw_sha256']=bypath[r['source_mat']]['sha256'];r['archive_path']=bypath[r['source_mat']]['archive_path']
 csvwrite(OUT/'01_总台账/运行索引_398条.csv',runs)
 fields=list(runs[0])+sorted(allkeys-set(runs[0]))
 merged=[]
 for r,m in zip(runs,metricsraw):merged.append({**m['metrics'],**r})
 csvwrite(OUT/'01_总台账/全部运行指标_原字段保留.csv',merged,fields)
 save(OUT/'_build/run_metrics.json',metricsraw);save(OUT/'_build/runs.json',runs)
 save(OUT/'05_核验与复现/source_inventory.json',allfiles)
 csvwrite(OUT/'01_总台账/全部文件索引.csv',allfiles)
 csvwrite(OUT/'01_总台账/全部CSV数据集索引.csv',datasets)
 save(OUT/'05_核验与复现/initial_integrity_issues.json',issues)
 save(OUT/'05_核验与复现/path_mapping.json',dict(old_root=str(OLD),current_root=str(ROOT),archive_root='B_weeks_1_to_4',
  instruction='Use current_path for live files, historical_path for original provenance, archive_path for restoring the complete archive. No original frozen source has been rewritten.'))
 for scope in ('motor_stage1','week1_review','initial_research_review','planning_context','reference_document'):
  for item in allfiles:
   if item['source_scope']==scope and (item['role']=='document' or item['current_path'].endswith('baseline_motor_reference.json')):
    q=OUT/'03_原始依据与报告'/item['archive_path'];q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(item['current_path'],q)
 for item in allfiles:
  p=Path(item['current_path'])
  if item['source_scope']=='B_weeks_1_to_4' and p.suffix=='.md' and ('reports' in p.parts or p.parent==ROOT or p.name.startswith('README')):
   q=OUT/'03_原始依据与报告'/item['archive_path'];q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,q)
 summary=dict(date='2026-10-27',source_files=len(allfiles),source_bytes=sum(f['bytes'] for f in allfiles),new_executions=len(runs),
  legacy_trajectories=400,legacy_paired_tasks=200,versions=dict(collections.Counter(r['version'] for r in runs)),
  csv_datasets=len(datasets),issues=issues,root=str(ROOT),out=str(OUT))
 save(OUT/'_build/inventory_summary.json',summary);print(json.dumps(summary,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
