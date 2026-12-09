from pathlib import Path
import csv,json,sqlite3,math,zipfile,hashlib,xml.etree.ElementTree as ET,posixpath,datetime
out=Path(__file__).resolve().parent.parent;root=out.parent
def load(p):return json.loads(Path(p).read_text('utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
files=load(out/'05_核验与复现/source_inventory.json');s=load(out/'05_核验与复现/catalog_summary.json')
changes=[]
for f in files:
 p=Path(f['current_path'])
 if not p.exists() or p.stat().st_size!=f['bytes'] or sha(p)!=f['sha256']:changes.append(f['current_path'])
assert not changes,changes
con=sqlite3.connect(out/'01_总台账/B方案数据总库.sqlite')
assert con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
assert con.execute('SELECT count(*) FROM executions').fetchone()[0]==398
assert con.execute('SELECT count(*) FROM legacy').fetchone()[0]==400
assert con.execute('SELECT count(*) FROM configs').fetchone()[0]==798
assert con.execute('SELECT count(*) FROM csv_file_map').fetchone()[0]==628
assert con.execute('SELECT count(*) FROM field_dictionary').fetchone()[0]==105
representatives=con.execute('SELECT m.sha256,MIN(f.current_path) FROM csv_file_map m JOIN files f USING(file_id) GROUP BY m.sha256').fetchall()
checked_csv_rows=0;nonrectangular=[]
for sh,path in representatives:
 header=con.execute('SELECT header_json FROM csv_blobs WHERE sha256=?',(sh,)).fetchone()[0]
 stored=iter(con.execute('SELECT row_number,values_json FROM csv_rows WHERE sha256=? ORDER BY row_number',(sh,)))
 with Path(path).open(encoding='utf-8-sig',newline='') as f:
  reader=csv.reader(f);hh=next(reader,[]);assert hh==json.loads(header)
  for n,row in enumerate(reader,1):
   actual=next(stored);assert actual[0]==n and json.loads(actual[1])==row,(path,n)
   if len(row)!=len(hh):nonrectangular.append([path,n,len(row),len(hh)])
   checked_csv_rows+=1
  assert next(stored,None) is None
assert checked_csv_rows==235032
raw=load(out/'_build/run_metrics.json');metric_checks=0
with (out/'01_总台账/全部运行指标_原字段保留.csv').open(encoding='utf-8-sig') as f:flat_rows={r['run_id']:r for r in csv.DictReader(f)}
for r in raw:
 actual=dict(con.execute('SELECT field,raw_text FROM metrics WHERE run_id=?',(r['run_id'],)))
 assert actual==r['metrics'];assert all(flat_rows[r['run_id']][k]==v for k,v in r['metrics'].items());metric_checks+=len(actual)
con.close()

# Cross-check exported historical configuration values against the independently saved S6 manifest.
with Path('D:/Three motors journal/results/s6_formal_20261008_153032_765/sample_manifest.csv').open(encoding='utf-8-sig') as f:
 original={(r['case_id'],r['method_id']):r for r in csv.DictReader(f)}
config_checks=0;max_relative=0
for r in load(out/'05_核验与复现/config_inventory.json'):
 if r['version']!='LEGACY':continue
 cfg=r['cfg'];p=cfg['plant'];row=original[(r['case_id'],cfg['method_id'])]
 checks=[(p['Udc'],row['true_Udc_V']),(p['Jbeta'],row['true_Jbeta']),(p['bbeta'],row['true_bbeta']),(cfg['scenario']['report_delay'],row['report_delay_s'])]
 for key in ('J','k','c','b','Rs','Ld','Lq','psi'):
  checks += [(p[key][i],row[f'true_{key}{i+1}']) for i in range(3)]
 for a,b in checks:
  b=float(b);assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9),(r['run_id'],a,b)
  max_relative=max(max_relative,abs(a-b)/max(abs(a),1e-15));config_checks+=1

# Inspect native XLSX XML, including absolute package relationship targets.
book=out/'01_总台账/B方案_全量数据总台账.xlsx';ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'};relsns='{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
with zipfile.ZipFile(book) as z:
 assert z.testzip() is None
 wb=ET.fromstring(z.read('xl/workbook.xml'));rels=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
 mapping={r.attrib['Id']:r.attrib['Target'].lstrip('/') if r.attrib['Target'].startswith('/') else posixpath.normpath('xl/'+r.attrib['Target']) for r in rels}
 strings=ET.fromstring(z.read('xl/sharedStrings.xml'));ss=[''.join(x.itertext()) for x in strings]
 expected={'运行指标':398,'历史400轨迹':400,'任务配置索引':258,'版本与证据':6,'CSV数据集':628,'全部文件':3952,'电机与文献参数':len(load(out/'_build/workbook_data.json')['parameters']),'字段字典':105}
 worksheets=[];formula_count=0;panes={};values={}
 for sheet in wb.find('m:sheets',ns):
  name=sheet.attrib['name'];xml=ET.fromstring(z.read(mapping[sheet.attrib[relsns+'id']]));cells=xml.findall('.//m:sheetData/m:row/m:c',ns)
  formula_count+=len(xml.findall('.//m:f',ns));assert not [c for c in cells if c.attrib.get('t')=='e']
  colA=[c for c in cells if c.attrib.get('r','').startswith('A') and c.attrib.get('r','')[1:].isdigit() and c.find('m:v',ns) is not None]
  if name in expected:assert len(colA)-1==expected[name],(name,len(colA)-1)
  pane=xml.find('.//m:pane',ns);panes[name]=pane.attrib if pane is not None else None
  if name!='总览':assert pane is not None and float(pane.attrib.get('xSplit','0'))==2 and float(pane.attrib.get('ySplit','0'))==1,(name,panes[name])
  if name=='总览':
   for c in cells:
    if c.attrib['r'] in ['B5','B6','B7','B8','B9','B10','B11','B12']:values[c.attrib['r']]=float(c.find('m:v',ns).text)
  worksheets.append(name)
 assert len(worksheets)==9 and formula_count==8
 assert values==dict(B5=40,B6=98,B7=84,B8=176,B9=398,B10=400,B11=258,B12=3952)
tables=[x for x in z.namelist() if x.startswith('xl/tables/') and x.endswith('.xml')]
assert len(tables)==8
formula_check=load(out/'05_核验与复现/xlsx_formula_check_normalized.json');assert formula_check['formula_count']==8 and formula_check['error_count']==0
rebase=[]
for p in (out/'_build').glob('path_*/evidence/path_rebase_receipt.json'):rebase.append(load(p))
assert len(rebase)==4 and all(r['numeric_and_nonmatching_values_preserved'] and not r['simulation_run'] for r in rebase)
(out/'05_核验与复现/path_rebase_verification.json').write_text(json.dumps(rebase,ensure_ascii=False,indent=2),encoding='utf-8')
old=load(root/'week2_20261025_v1/evidence/week1_concurrent_changes.json')['changed'][0]
known=next(f for f in files if f['current_path']==str(root/'data/week1_peak_summary.json'));assert known['sha256']==old['actual']
archive=load(out/'05_核验与复现/full_archive_receipt.json');p=Path(archive['archive']);assert p.stat().st_size==archive['archive_bytes']
with zipfile.ZipFile(p) as z:assert len(z.infolist())==archive.get('archive_members',3955)
report=dict(status='VERIFIED',date='2026-10-27',source_files_rehashed=3952,source_changes=changes,source_legacy_hash_matches=400,
 historical_hash_checks=s['historical_hash_checks'],historical_hash_mismatches=s['historical_hash_mismatches'],
 known_preexisting_metadata_change=old,sqlite_integrity='ok',csv_contents_checked=len(representatives),csv_rows_checked=checked_csv_rows,
 nonrectangular_source_rows=nonrectangular,metric_cells_checked=metric_checks,historical_config_values_checked=config_checks,
 historical_config_max_relative_difference=max_relative,xlsx_sheets=worksheets,xlsx_formulas=formula_count,
 xlsx_summary_cached_values=values,xlsx_tables=len(tables),xlsx_freeze_panes=panes,
 formula_engine_validation='Artifact Tool recalculation and input perturbation 40->39->40; static native XML scan passed',
 libreoffice_available=False,native_excel_recalculation_claimed=False,
 original_formula_checker_note='Unmodified checker skipped absolute /xl targets and treated quoted criteria as names. Local copy normalizes targets and excludes Excel string literals; all9 sheets and8 formulas checked, no errors. Original utility unchanged; prior diagnostics retained.',
 xlsx_static_soft_warnings=formula_check['errors'],
 rebase_copy_versions_checked=4,simulation_rerun=False,full_archive_receipt=archive)
(out/'05_核验与复现/catalog_verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ('known_preexisting_metadata_change','xlsx_freeze_panes','full_archive_receipt','nonrectangular_source_rows')},ensure_ascii=False,indent=2))
