from pathlib import Path
import json,csv,sqlite3,collections
out=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_text('utf-8'))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def write(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
files=load(out/'05_核验与复现/source_inventory.json');runs=load(out/'_build/runs.json')
metricpaths={r['source_csv'] for r in runs};changes=[]
for f in files:
 old=f['role'];p=Path(f['current_path'])
 if old=='atomic_metrics' and str(p) not in metricpaths:f['role']='derived_table'
 if p.suffix=='.mat' and (p.name=='counterfactual_snapshots.mat' or any(x in p.parts for x in ('calibration_margin','validation_margin','validation_fresh_margin','calibration_windows','validation_windows'))):f['role']='counterfactual_windows'
 if f['source_scope']=='motor_stage1' and p.suffix=='.mat' and 'rows' in p.parts:f['role']='derived_metric_packet'
 if old!=f['role']:changes.append(dict(file_id=f['file_id'],path=str(p),old_role=old,new_role=f['role']))
assert sum(f['role']=='atomic_metrics' for f in files)==398
save(out/'05_核验与复现/source_inventory.json',files);write(out/'01_总台账/全部文件索引.csv',files)
ds=list(csv.DictReader((out/'01_总台账/全部CSV数据集索引.csv').open(encoding='utf-8-sig')));roles={f['file_id']:f['role'] for f in files}
for d in ds:d['role']=roles[d['file_id']]
write(out/'01_总台账/全部CSV数据集索引.csv',ds)
data=load(out/'_build/workbook_data.json');data['files']=files;data['datasets']=ds;save(out/'_build/workbook_data.json',data)
con=sqlite3.connect(out/'01_总台账/B方案数据总库.sqlite');con.executemany('UPDATE files SET role=? WHERE file_id=?',[(f['role'],f['file_id']) for f in files]);con.commit();con.close()
save(out/'05_核验与复现/catalog_role_refinement.json',dict(reason='Classify atomic metrics by the398 primary CSV paths, not filename suffix; explicitly identify held-window packets and stage1 row summaries. Raw files and run counts unchanged.',changes=changes,role_counts=dict(collections.Counter(f['role'] for f in files))))
print('ROLES_REFINED',len(changes))
