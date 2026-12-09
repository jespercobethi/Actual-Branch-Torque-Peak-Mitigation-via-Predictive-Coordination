from pathlib import Path
import json,csv,hashlib,sqlite3,collections,math,re
OUT=Path(__file__).resolve().parent.parent;ROOT=OUT.parent;OLD='D:/三电机设计与实际支路峰值约束'
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def save(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
def read(p):return list(csv.DictReader(Path(p).open(encoding='utf-8-sig',newline='')))
def csvout(name,rows):
 with (OUT/'01_总台账'/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def resolve(s):
 s=str(s).replace('\\','/');return str(ROOT).replace('\\','/')+s[len(OLD):] if s.lower().startswith(OLD.lower()) else s
def typed(v):
 if v in ('','NaN','nan','Inf','-Inf'):return None
 try:
  f=float(v);return f if math.isfinite(f) else None
 except (ValueError,TypeError):return v

files=load(OUT/'05_核验与复现/source_inventory.json');by_path={Path(r['current_path']).as_posix().lower():r for r in files}
runs=load(OUT/'_build/runs.json');raw=load(OUT/'_build/run_metrics.json');configs=load(OUT/'05_核验与复现/config_inventory.json')
cfgmap={r['run_id']:r['cfg'] for r in configs};assert len(cfgmap)==798
tasks={};meta=[];taskfull={}
for record in configs:
 cfg=record['cfg'];scenario={k:v for k,v in cfg['scenario'].items() if k!='name'}
 physical=dict(plant=cfg['plant'],scenario=scenario,numerics=cfg['numerics'],measurement=cfg['measurement'],initial_state=cfg.get('initial_state',[0]*14))
 signature=digest(physical);tid='TASK_'+signature[:16]
 if tid not in tasks:
  tasks[tid]=dict(task_id=tid,physical_config_sha256=signature,representative_case=record['case_id'],plant_seed=cfg['sample']['seed'],noise_seed=cfg['measurement']['seed'],scenario_class=cfg['sample']['class'],Tend_s=cfg['numerics']['Tend'],versions=set(),executions=0,new_executions=0,legacy_executions=0)
  taskfull[tid]=physical
 t=tasks[tid];t['versions'].add(record['version']);t['executions']+=1;t['new_executions']+=record['version']!='LEGACY';t['legacy_executions']+=record['version']=='LEGACY'
 meta.append(dict(run_id=record['run_id'],task_id=tid,plant_seed=cfg['sample']['seed'],noise_seed=cfg['measurement']['seed'],scenario_class=cfg['sample']['class'],Tend_s=cfg['numerics']['Tend'],controller_config_sha256=digest(cfg['controller'])))
metamap={r['run_id']:r for r in meta}
for t in tasks.values():t['versions']=';'.join(sorted(t['versions']))
csvout('任务与重复执行索引.csv',list(tasks.values()));save(OUT/'05_核验与复现/physical_task_configs.json',taskfull)
selected=[];full=[];values=[];field_seen=collections.defaultdict(list)
for r,m in zip(runs,raw):
 assert r['run_id']==m['run_id'];q=m['metrics'];z=metamap[r['run_id']]
 role=r['original_split'];current='已观察开发/回归'
 if r['version']=='W3v1' and role=='validation':current='原验证；后续v2修复已使用'
 elif r['version']=='W3v2' and role=='validation_fresh':current='历史验证；W003/W007用于第四周机制开发'
 elif r['version']=='W4' and role=='validation':current='第四周冻结验证结果；再开发需新样本'
 elif 'calibration' in role:current='校准用途；不得并入独立验证'
 display=dict(run_id=r['run_id'],version=r['version'],stage=r['stage'],case_id=r['case_id'],variant=r['variant'],role_at_run=role,current_use=current,
  task_id=z['task_id'],scenario_class=z['scenario_class'],plant_seed=z['plant_seed'],noise_seed=z['noise_seed'],Tend_s=z['Tend_s'],
  tau_peak_Nm=typed(q.get('tau_peak_Nm','')),angle_rmse_deg=typed(q.get('angle_rmse_deg','')),
  capacity_share_rms_Nm=typed(q.get('capacity_share_rms_Nm','')),numeric_failure_steps=typed(q.get('numeric_failure_steps','')),
  candidate_numeric_failures=typed(q.get('candidate_numeric_failures','')),legacy_software_failure=typed(q.get('legacy_software_failure','')),
  admitted_updates=typed(q.get('admitted_updates','')),total_governance_steps=typed(q.get('total_governance_steps','')),
  tail_settled_observed=typed(q.get('tail_settled_observed','')),common_excess_peak_Nm=typed(q.get('common_excess_peak_Nm','')),
  source_mat=r['source_mat'],source_csv=r['source_csv'],archive_path=r['archive_path'],raw_sha256=r['raw_sha256'])
 selected.append(display);full.append({**q,**r,**z,'current_use':current})
 for key,val in q.items():
  field_seen[key].append((r['version'],val))
  num=typed(val);typ='number' if isinstance(num,(int,float)) else ('missing' if val=='' else ('nonfinite' if val in ('NaN','Inf','-Inf') else 'text'))
  values.append((r['run_id'],key,val,num if typ=='number' else None,typ))
csvout('运行指标与用途_398条.csv',selected)
fields=list(dict.fromkeys(k for r in full for k in r))
with (OUT/'01_总台账/全部运行指标_原字段保留.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(full)

legacy_metrics=read('D:/Three motors journal/results/s6_formal_20261008_153032_765/paired_metrics.csv');lm={(r['case_id'],r['method_id']):r for r in legacy_metrics}
legacy=[]
for c in configs:
 if c['version']!='LEGACY':continue
 cfg=c['cfg'];rid=c['run_id'];label=rid.split('::')[1];p=Path('D:/Three motors journal/results/s6_formal_20261008_153032_765')/(label+'.mat');q=lm[(c['case_id'],cfg['method_id'])];ff=by_path[p.as_posix().lower()]
 legacy.append(dict(run_id=rid,task_id=metamap[rid]['task_id'],case_id=c['case_id'],method=cfg['method_id'],class_id=cfg['sample']['class'],plant_seed=cfg['sample']['seed'],
  tau_peak_Nm=typed(q['tau_peak_Nm']),angle_rmse_deg=typed(q['angle_rmse_deg']),current_use='原S6冻结测试；B中已观察输入/开发',source_mat=str(p),sha256=ff['sha256'],archive_path=ff['archive_path']))
assert len(legacy)==400;csvout('历史冻结轨迹_400条.csv',legacy)

definitions={
 'tau_peak_Nm':('N·m','完整轨迹实际柔性支路转矩绝对峰值；不是电机电磁转矩','所有版本'),
 'angle_rmse_deg':('deg','相对于原始参考的叶片角度RMSE','所有版本'),
 'capacity_share_rms_Nm':('N·m','按上报能力比例计算的实际支路共享误差RMS','所有版本'),
 'numeric_failure_steps':('updates','实际数值回退/故障更新计数；不能用旧numeric_failure布尔字段替代','W3/W4'),
 'candidate_numeric_failures':('updates','未必执行的治理候选求解故障更新数','W4'),
 'legacy_software_failure':('flag','沿用原软件电流/速度/跟踪/求解等阈值；不等于峰值研究界验收','所有版本'),
 'failure':('flag','继承study.evaluate的失败判据；保留原值','所有版本'),
 'status':('text','继承性能判据状态，不等于MAT/CSV是否保存成功','所有版本'),
 'experimental_status':('text','任务输出完成状态，与控制性能判据分开','W2/W3/W4'),
 'admitted_updates':('updates','治理候选实际改变下发总量超过0.02 N·m的次数','W4'),
 'total_governance_steps':('updates','第三周总量治理改变量超过0.02 N·m的次数；不能替代W4 admitted_updates','W3'),
 'common_excess_peak_Nm':('N·m','所有策略共同研究界下的实际最大越界量；跨方法比较优先使用','W3/W4'),
 'actual_output_excess_peak_Nm':('N·m','按策略自身研究界计算；无约束基线界为Inf时可为0，不代表实际安全','W2/W3/W4'),
 'output_limit_Nm':('N·m','策略自身数值研究界；Inf代表未施加，不是机械额定','所有版本'),
 'max_uniform_slack_Nm':('N·m','第三周最优统一名义松弛诊断；正值不表示满足硬界，W4 guard可为NaN','W3/W4'),
 'completion_entry_s':('s','原始参考结束后首次持续0.2s进带；以后仍可能出带','W2/W3/W4'),
 'tail_settled_entry_s':('s','最后一次出带后保持到记录结束的入带时刻，末端至少剩0.2s','W3/W4'),
 'tail_settled_observed':('flag','末端持续入带是否观察到；0时相应时间删失，不填6s','W3/W4'),
 'load_work_J':('J','带符号负载机械功；倒退可导致降低或负值，不能直接当节能','W3/W4'),
 'energy_input_J':('J','模型交流电输入能量的时间积分，含正负方向','所有版本'),
 'executed_1ms_uncovered_updates':('updates','相对冻结审计裕度的实际下一1ms预测误差超出计数，非独立样本','W3/W4'),
 'applied_margin_uncovered_updates':('updates','相对策略记录/候选使用裕度的误差计数；准入拒绝时不代表实际强制约束','W4'),
 'instrumented_full_control_p95_ms':('ms','单轨迹仪器化桌面控制耗时P95；并发含诊断，不是硬实时WCET','W2/W3/W4')}
dictionary=[]
for key,entries in sorted(field_seen.items()):
 known=key in definitions
 unit,desc,scope=definitions.get(key,('见原字段/代码','保留原始字段；本次未重定义，须按对应版本evaluate/metrics源码解释',';'.join(sorted({v for v,_ in entries}))))
 dictionary.append(dict(field=key,unit=unit,definition=desc,applicability=scope,definition_status='关键口径已核对' if known else '原字段保留-定位源码',
  present_rows=len(entries),blank_cells=sum(v=='' for _,v in entries),nonfinite_cells=sum(v in ('NaN','Inf','-Inf') for _,v in entries),
  source_location='各周matlab中的evaluate.m；冻结vendor/source/+coord/metrics.m与+study/evaluate.m',missing_policy='缺字段=未提供/不适用；空值、NaN、Inf原样保留，不填0'))
csvout('字段字典.csv',dictionary)

params=[];cfg=next(c['cfg'] for c in configs if c['version']=='W4');P=cfg['controller']
units={'p':'极对数','Rs':'Ω','Ld':'H','Lq':'H','psi':'Wb','J':'kg·m²','b':'N·m·s/rad','N':'减速比','k':'N·m/rad','c':'N·m·s/rad','Jbeta':'kg·m²','bbeta':'N·m·s/rad','Udc':'V DC','Imax':'A dq参考','Kt':'N·m/A'}
for key,unit in units.items():
 v=P[key];vv=v if isinstance(v,list) else [v]
 for i,x in enumerate(vv,1):params.append(dict(model='M_f名义研究模型',parameter=key,branch=i if len(vv)>1 else '共用',value=x,unit=unit,status='假设/继承参数；非实机辨识或新设计',source='冻结控制器配置；第一周单位审计'))
ref=load('E:/ChatGPT/第二论文/motor_design_stage1/baseline_motor_reference.json')
for group in ('rated_reference','geometry_reference_mm','winding_reference','magnet_reference','steel_reference'):
 for key,v in ref[group].items():params.append(dict(model='师兄文献参考标签',parameter=group+'.'+key,branch='共用',value=v if v is not None else '缺失/未闭合',unit='mm' if group.endswith('_mm') else '按字段后缀/原文标签',status='文献标签；量定义及场复现未全部闭合',source=ref['source']))
csvout('电机参数与原文标签.csv',params)
versions=[
 dict(version='LEGACY',new_execution=0,role='400条既有轨迹/200配对任务',conclusion='原S6冻结测试，在B中已观察使用',caution='不计本方案新增仿真'),
 dict(version='W1',new_execution=0,role='只读数据定位和单位审计',conclusion='原始数值保留；必须连同第二周更正说明阅读',caution='峰值比非传递增益；历史过零非临近峰值；固定时刻非在线预测'),
 dict(version='W2',new_execution=40,role='开发与回归',conclusion='窗口/硬界试验未取得有效降峰',caution='60/80/100 kN·m是数值输入；不可行回退不代表输出可行'),
 dict(version='W3v1',new_execution=98,role='首次实现、校准及当时验证',conclusion='保留2883次数值回退的失败版本',caution='不能把该版治理降峰作为最终收益'),
 dict(version='W3v2',new_execution=84,role='LP修复、观察复验和新W验证',conclusion='数值问题修复；治理仍损害重载任务',caution='重复利用的比较表行不计新增执行'),
 dict(version='W4',new_execution=176,role='机制消融、新校准与F验证',conclusion='原治理重载平均峰值增加10.83%；四种guard均未介入',caution='回到窗口基线不等于主动降峰；全部未过综合门槛')]
csvout('版本与证据关系.csv',versions)

# Historical checks follow the renamed root, without rewriting their original manifests.
audits=[]
for filename,base,kind in [
 ('week4_20261026_v1/evidence/week3_before_manifest.json',None,'W4记录的W3文件'),
 ('week3_20261026_v1/evidence/week2_before_manifest.json',None,'W3记录的W2文件'),
 ('week4_20261026_v1/evidence/frozen_execution_manifest.json',ROOT/'week4_20261026_v1','W4执行源冻结'),
 ('week3_20261026_v2/evidence/prevalidation_source_manifest.json',ROOT/'week3_20261026_v2','W3v2执行源冻结')]:
 obj=load(ROOT/filename);items=obj['files'] if isinstance(obj,dict) else obj
 for r in items:
  path=Path(base/r['path']) if base else Path(resolve(r['path']));found=by_path.get(path.as_posix().lower())
  audits.append(dict(check=kind,path=str(path),expected_sha256=r['sha256'],actual_sha256=found['sha256'] if found else '',status='MATCH' if found and found['sha256']==r['sha256'] else 'MISMATCH_OR_MISSING'))
csvout('历史冻结哈希核对.csv',audits)

# One SQLite store for every source CSV, including historical derived views; raw trajectories stay as MAT.
db=OUT/'01_总台账/B方案数据总库.sqlite';assert not db.exists(),'Database already exists; preserve existing catalog'
con=sqlite3.connect(db);con.executescript('''
CREATE TABLE files(file_id TEXT PRIMARY KEY,scope TEXT,role TEXT,bytes INTEGER,sha256 TEXT,current_path TEXT,historical_path TEXT,archive_path TEXT);
CREATE TABLE executions(run_id TEXT PRIMARY KEY,version TEXT,stage TEXT,case_id TEXT,variant TEXT,task_id TEXT,role_at_run TEXT,current_use TEXT,source_mat TEXT,source_csv TEXT);
CREATE TABLE metrics(run_id TEXT,field TEXT,raw_text TEXT,numeric_value REAL,value_type TEXT,PRIMARY KEY(run_id,field));
CREATE TABLE configs(run_id TEXT PRIMARY KEY,config_json TEXT);
CREATE TABLE tasks(task_id TEXT PRIMARY KEY,physical_sha256 TEXT,config_json TEXT);
CREATE TABLE legacy(run_id TEXT PRIMARY KEY,task_id TEXT,case_id TEXT,method TEXT,tau_peak_Nm REAL,angle_rmse_deg REAL,source_mat TEXT);
CREATE TABLE csv_blobs(sha256 TEXT PRIMARY KEY,header_json TEXT,row_count INTEGER);
CREATE TABLE csv_file_map(file_id TEXT PRIMARY KEY,sha256 TEXT);
CREATE TABLE csv_rows(sha256 TEXT,row_number INTEGER,values_json TEXT,PRIMARY KEY(sha256,row_number));
''')
con.executemany('INSERT INTO files VALUES(?,?,?,?,?,?,?,?)',[(f['file_id'],f['source_scope'],f['role'],f['bytes'],f['sha256'],f['current_path'],f['historical_path'],f['archive_path']) for f in files])
con.executemany('INSERT INTO executions VALUES(?,?,?,?,?,?,?,?,?,?)',[(r['run_id'],r['version'],r['stage'],r['case_id'],r['variant'],r['task_id'],r['role_at_run'],r['current_use'],r['source_mat'],r['source_csv']) for r in selected])
con.executemany('INSERT INTO metrics VALUES(?,?,?,?,?)',values)
con.executemany('INSERT INTO configs VALUES(?,?)',[(r['run_id'],canon(r['cfg'])) for r in configs])
con.executemany('INSERT INTO tasks VALUES(?,?,?)',[(t, tasks[t]['physical_config_sha256'],canon(cfg)) for t,cfg in taskfull.items()])
con.executemany('INSERT INTO legacy VALUES(?,?,?,?,?,?,?)',[(r['run_id'],r['task_id'],r['case_id'],r['method'],r['tau_peak_Nm'],r['angle_rmse_deg'],r['source_mat']) for r in legacy])
seen=set();csvrowcount=0;csvfiles=0
for f in files:
 if not f['current_path'].lower().endswith('.csv'):continue
 csvfiles+=1;sh=f['sha256'];con.execute('INSERT INTO csv_file_map VALUES(?,?)',(f['file_id'],sh))
 if sh in seen:continue
 seen.add(sh)
 with Path(f['current_path']).open(encoding='utf-8-sig',newline='') as stream:
  reader=csv.reader(stream);header=next(reader,[]);batch=[];n=0
  for n,row in enumerate(reader,1):
   batch.append((sh,n,json.dumps(row,ensure_ascii=False)))
   if len(batch)>=1000:con.executemany('INSERT INTO csv_rows VALUES(?,?,?)',batch);batch=[]
  if batch:con.executemany('INSERT INTO csv_rows VALUES(?,?,?)',batch)
 con.execute('INSERT INTO csv_blobs VALUES(?,?,?)',(sh,json.dumps(header,ensure_ascii=False),n));csvrowcount+=n
con.executescript('CREATE INDEX metrics_field ON metrics(field); CREATE INDEX executions_task ON executions(task_id); CREATE INDEX files_hash ON files(sha256);')
con.commit();assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok';con.close()

summary=load(OUT/'_build/inventory_summary.json');summary.update(task_config_groups=len(tasks),new_execution_task_groups=len({r['task_id'] for r in selected}),
 legacy_task_groups=len({r['task_id'] for r in legacy}),distinct_csv_contents=len(seen),stored_csv_rows=csvrowcount,metric_fields=len(dictionary),
 historical_hash_checks=len(audits),historical_hash_mismatches=sum(a['status']!='MATCH' for a in audits))
save(OUT/'05_核验与复现/catalog_summary.json',summary)
save(OUT/'_build/workbook_data.json',dict(summary=summary,runs=selected,legacy=legacy,tasks=list(tasks.values()),files=files,datasets=read(OUT/'01_总台账/全部CSV数据集索引.csv'),dictionary=dictionary,parameters=params,versions=versions))
print(json.dumps(summary,ensure_ascii=False,indent=2))
