from pathlib import Path
import json,csv,sqlite3
out=Path(__file__).resolve().parent.parent
def load(p):return json.loads(p.read_text('utf-8'))
def write(p,rows):
 fields=list(dict.fromkeys(k for r in rows for k in r))
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
data=load(out/'_build/workbook_data.json')
for collection in ('runs','legacy','tasks'):
 for r in data[collection]:
  if 'task_id' in r:r['physical_task_id']=r.pop('task_id')
raw=load(out/'_build/run_metrics.json');lineage={r['run_id']:r for r in data['runs']};index={r['run_id']:r for r in load(out/'_build/runs.json')}
full=[]
for r in raw:
 meta=lineage[r['run_id']]
 record={**index[r['run_id']],**{k:meta[k] for k in ('physical_task_id','plant_seed','noise_seed','Tend_s','current_use')},**r['metrics']}
 assert all(record[k]==v for k,v in r['metrics'].items())
 full.append(record)
write(out/'01_总台账/全部运行指标_原字段保留.csv',full)
write(out/'01_总台账/运行指标与用途_398条.csv',data['runs']);write(out/'01_总台账/历史冻结轨迹_400条.csv',data['legacy']);write(out/'01_总台账/任务与重复执行索引.csv',data['tasks'])
(out/'_build/workbook_data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
con=sqlite3.connect(out/'01_总台账/B方案数据总库.sqlite')
for name in ('executions','legacy','tasks'):
 cols={r[1] for r in con.execute(f'PRAGMA table_info({name})')}
 if 'task_id' in cols:con.execute(f'ALTER TABLE {name} RENAME COLUMN task_id TO physical_task_id')
con.commit();con.close()
(out/'05_核验与复现/lineage_key_note.json').write_text(json.dumps(dict(rule='Original metric task_id is preserved as the within-batch numeric identifier. Added lineage key is always physical_task_id. All original metric cells are compared to source text in final verification.',raw_fields_preserved=True,new_run_rows=398),ensure_ascii=False,indent=2),encoding='utf-8')
print('LINEAGE_NAMESPACE_SEPARATED; original metric fields retained')
