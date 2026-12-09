from pathlib import Path
import csv,json,hashlib,math

def read_json(path):
    with Path(path).open(encoding='utf-8-sig') as f:return json.load(f)
def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def equal(a,b):
    try:
        x=float(a);y=float(b)
        return x==y or math.isnan(x) and math.isnan(y)
    except (TypeError,ValueError):return a==b
def check_summary(path,expected):
    q=read_json(path)
    assert q['status']=='COMPLETED' and q['new_trajectories']==expected,'Incomplete derived summary'
    assert not q['task_failures'],'Task failures are not a completed G0 run'
    return q
def verify(root):
    root=Path(root);results=root/'results';manifest=read_json(root/'evidence/run_manifest.json')
    checks=[]
    def ck(name,ok,detail):
        checks.append(dict(name=name,passed=bool(ok),detail=detail))
        assert ok,name
    counts={'observed_baselines':8,'ablations':16,'development':24,'calibration':8,'context_development':24,'validation':96}
    rows=[]
    for stage,n in counts.items():
        folder=results/stage;done=list(folder.glob('*_DONE.json'));failed=list(folder.glob('*_FAILED.json'))
        ck(stage+' counts',len(done)==n and not failed,dict(done=len(done),failed=len(failed)))
        for file in done:
            q=read_json(file);label=q['label']
            ck(label+' identity',q['status']=='DONE' and q['manifest_id']==manifest['manifest_id'],q['manifest_id'])
            for suffix,field in [('.mat','mat_sha256'),('_metrics.csv','csv_sha256')]:
                f=folder/(label+suffix)
                ck(label+suffix+' bytes',f.exists() and hashlib.sha256(f.read_bytes()).hexdigest()==q[field],q[field])
            rr=read_csv(folder/(label+'_metrics.csv'));ck(label+' one metric row',len(rr)==1,len(rr))
            rr[0]['stage']=stage;rows.extend(rr)
    merged=read_csv(results/'all_metrics.csv')
    key=lambda r:(r['stage'],r['case_id'],r['variant'])
    expected={key(x):x for x in rows};actual={key(x):x for x in merged}
    ck('no missing/duplicate aggregated tasks',len(merged)==len(actual)==176 and expected.keys()==actual.keys(),len(merged))
    for k,row in expected.items():
        ck('aggregated row '+str(k),all(equal(v,actual[k][field]) for field,v in row.items()),'all task fields agree with committed CSV')
    summary=check_summary(results/'week4_summary.json',176)
    ck('no numerical fallback',summary['total_numeric_failures']==0 and summary['total_candidate_numeric_failures']==0,'execution and candidate')
    ck('controller checks',summary['controller_checks']['checks']==214 and summary['controller_checks']['all_passed'],214)
    ck('validation per-policy windows',len(summary['window_coverage'])==6 and all(x['trajectories']==16 for x in summary['window_coverage']),6)
    for stage,n in [('calibration',8),('validation',96)]:
        folder=results/(stage+'_windows');done=list(folder.glob('*_DONE.json'))
        ck(stage+' complete window tasks',len(done)==n and len(list(folder.glob('*_errors.csv')))==n,n)
        for file in done:
            q=read_json(file);ck(file.stem+' identity',q['manifest_id']==manifest['manifest_id'],q['manifest_id'])
            for suffix,field in [('.mat','mat_sha256'),('_errors.csv','csv_sha256')]:
                f=folder/(q['label']+suffix)
                ck(q['label']+suffix+' bytes',f.exists() and hashlib.sha256(f.read_bytes()).hexdigest()==q[field],q[field])
    marker=read_json(root/'evidence/PIPELINE_DONE.json')
    ck('whole pipeline marker',marker['manifest_id']==manifest['manifest_id'] and marker['trajectories']==176 and marker['window_audits']==104,marker)
    return dict(checks=len(checks),passed=sum(x['passed'] for x in checks),all_passed=True,details=checks)

if __name__=='__main__':
    import sys
    root=Path(sys.argv[1]);report=verify(root)
    (root/'evidence/derived_outputs_verified.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
