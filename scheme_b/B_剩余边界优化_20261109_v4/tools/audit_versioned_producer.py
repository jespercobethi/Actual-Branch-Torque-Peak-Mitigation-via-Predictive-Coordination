from pathlib import Path
import hashlib,json,csv,numpy as np
from scipy.io import loadmat
from independent_validation import raw_metrics,close
root=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def verify():
    for item in read(root/'evidence/versioned_source_freeze.json')['files']:assert sha(root/item['path'])==item['sha256'],item['path']
    for item in read(root/'evidence/monitor_frozen.json')['files']:assert sha(root/item['path'])==item['sha256'],item['path']
if __name__=='__main__':
    import sys
    verify()
    if len(sys.argv)>1 and sys.argv[1]=='preflight':print('PINNED_SOURCES_VERIFIED');raise SystemExit(0)
    assert read(root/'evidence/versioned_numerical_done.json')['tasks']==56
    old=root/'results/fresh_monitor';new=root/'results/fresh_monitor_versioned';oldw=root/'results/fresh_monitor_windows';neww=root/'results/fresh_monitor_versioned_windows'
    files=sorted(new.glob('*.mat'));assert len(files)==56
    fields=['t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power']
    checks=metrics=windows=window_checks=csvs=updates=0;index=[]
    for file in files:
        base=old/file.name;assert sha(base)==read(base.with_suffix('.DONE.json'))['sha256']
        assert read(file.with_suffix('.DONE.json'))['external_hash_pending']
        a=loadmat(base,simplify_cells=True);b=loadmat(file,simplify_cells=True)
        for field in fields:np.testing.assert_array_equal(a['r'][field],b['r'][field]);checks+=1
        assert len(a['r']['motion'])==len(b['r']['motion'])==6000
        for am,bm in zip(a['r']['motion'],b['r']['motion']):
            updates+=1
            for field in ['b_node_predictions','g4_monitor_predictions','g4_monitor_correction','U_requested']:
                np.testing.assert_array_equal(am[field],bm[field])
        raw,_=raw_metrics(b['r'])
        for key,value in raw.items():close(np.asarray(value),np.asarray(float(b['row'][key])),1e-6 if 'Nm' in key else 1e-10);metrics+=1
        ow=oldw/file.name;nw=neww/file.name;assert sha(ow)==read(ow.with_suffix('.DONE.json'))['mat_sha256']
        aw=loadmat(ow,simplify_cells=True,variable_names=['windows'])['windows'];bw=loadmat(nw,simplify_cells=True,variable_names=['windows'])['windows']
        if isinstance(aw,dict):aw=[aw];bw=[bw]
        assert len(aw)==len(bw)
        for av,bv in zip(aw,bw):
            assert av.keys()==bv.keys()
            for key in av:np.testing.assert_array_equal(av[key],bv[key]);window_checks+=1
            windows+=1
        for suffix in ['_legacy_errors.csv','_monitor_errors.csv','_features.csv']:
            assert (oldw/(file.stem+suffix)).read_bytes()==(neww/(file.stem+suffix)).read_bytes();csvs+=1
        for artifact in [file,nw,*[neww/(file.stem+s) for s in ['_legacy_errors.csv','_monitor_errors.csv','_features.csv']]]:
            index.append(dict(path=str(artifact.relative_to(root)),sha256=sha(artifact),bytes=artifact.stat().st_size))
        print(f'VERSIONED_AUDIT {file.stem}',flush=True)
    verify()
    result=dict(status='NUMERICAL_AND_HASH_AUDIT_PASSED_WAITING_ACTUAL_PRODUCER_EXIT',tasks=56,new_statistical_units=0,exact_physical_arrays=checks,
        exact_controller_monitor_updates=updates,independent_raw_metric_checks=metrics,windows=windows,exact_window_field_checks=window_checks,byte_exact_CSVs=csvs,
        externally_sealed_artifacts=index,old_heap_failures_reclassified=False,controller_reoptimized=False)
    (root/'reports/versioned_independent_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='externally_sealed_artifacts'},indent=2))
