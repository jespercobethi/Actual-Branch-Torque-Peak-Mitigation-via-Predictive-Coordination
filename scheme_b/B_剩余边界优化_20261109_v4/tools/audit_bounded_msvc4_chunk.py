from pathlib import Path
import json,hashlib,sys,numpy as np
from scipy.io import loadmat
from independent_validation import raw_metrics,close
root=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify_sources():
    for f in read(root/'evidence/bounded_msvc4_source_freeze.json')['files']:assert sha(root/f['path'])==f['sha256'],f['path']
verify_sources()
if len(sys.argv)>1 and sys.argv[1]=='preflight':print('BOUNDED_SOURCE_PREFLIGHT_PASSED');raise SystemExit(0)
runid=sys.argv[1];index=int(sys.argv[2]);assert runid.startswith('bounded_msvc4_') and runid.replace('_','').isalnum() and 1<=index<=24
folder=root/'results'/runid;process=read(folder/f'chunks/{index:03d}_process.json');assert process['actual_exit_code']==0 and not process['timed_out']
assert read(folder/f'chunks/{index:03d}_CLEANUP_DONE.json')['controller_modules_unloaded']
jobs=read(root/'config/bounded_msvc4_protocol.json')['jobs'][4*(index-1):4*index];assert len(jobs)==4
refindex={f['path'].replace('\\','/'):f['sha256'] for f in read(root/'reports/msvc_known56_independent_audit.json')['externally_sealed_artifacts']}
refindex.update({f['path'].replace('\\','/'):f['sha256'] for f in read(root/'reports/outer_interval_msvc_independent40_audit.json')['sealed_artifacts']})
physical=metrics=updates=window_fields=windows=csvs=0;sealed=[]
fields=['t','x','tau','Te','Ud','Uq','iq_ref','iq_ref_requested','beta_ref','capacity_true','capacity_reported','measurements','energy','sampled_power']
for job in jobs:
    label=job['case_id']+'__blade_handoff';file=folder/'trajectories'/(label+'.mat');window=folder/'windows'/(label+'.mat')
    reference=root/('results/fresh_outer_interval_msvc' if job['outer_interval'] else 'results/fresh_monitor_msvc')/(label+'.mat')
    reference_window=reference.parent.with_name(reference.parent.name+'_windows')/reference.name
    assert sha(reference)==refindex[str(reference.relative_to(root)).replace('\\','/')]
    assert sha(reference_window)==refindex[str(reference_window.relative_to(root)).replace('\\','/')]
    a=loadmat(reference,simplify_cells=True);b=loadmat(file,simplify_cells=True);r=b['r'];row=b['row']
    assert r['cfg']['sample']['seed']==job['seed_base']+job['sample_index'] and r['cfg']['measurement']['seed']==job['seed_base']*1000+job['sample_index']
    assert r['cfg']['sample']['split']==job['sample_split'] and len(r['motion'])==len(a['r']['motion'])==6000
    for key in fields:np.testing.assert_array_equal(a['r'][key],r[key]);physical+=1
    for key in ['b_node_predictions','g4_monitor_predictions','g4_monitor_correction','U_requested']+(['g4_outer_lower_Nm','g4_outer_upper_Nm'] if job['outer_interval'] else []):
        np.testing.assert_array_equal(np.stack([d[key] for d in a['r']['motion']]),np.stack([d[key] for d in r['motion']]))
    updates+=6000
    raw,_=raw_metrics(r)
    for key,value in raw.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);metrics+=1
    aw=loadmat(reference_window,simplify_cells=True,variable_names=['windows'])['windows'];bw=loadmat(window,simplify_cells=True,variable_names=['windows'])['windows']
    if isinstance(aw,dict):aw=[aw];bw=[bw]
    assert len(aw)==len(bw)
    for x,y in zip(aw,bw):
        assert x.keys()==y.keys()
        for key in x:np.testing.assert_array_equal(x[key],y[key]);window_fields+=1
        windows+=1
    for suffix in ['_legacy_errors.csv','_monitor_errors.csv','_features.csv']:
        target=window.parent/(label+suffix);original=reference_window.parent/(label+suffix)
        assert target.read_bytes()==original.read_bytes();csvs+=1;sealed.append(dict(path=str(target.relative_to(root)),sha256=sha(target)))
    sealed.extend(dict(path=str(p.relative_to(root)),sha256=sha(p)) for p in [file,window])
    print('BOUNDED_POST_EXIT_AUDIT',index,job['case_id'],flush=True)
verify_sources()
result=dict(status='PASS_BOUNDED_CHUNK_NATURAL_EXIT_AND_POST_EXIT_AUDIT',run_id=runid,chunk=index,actual_exit_code=0,tasks=4,
    exact_physical_arrays=physical,exact_controller_monitor_updates=updates,independent_raw_metric_checks=metrics,held_windows=windows,exact_window_fields=window_fields,byte_exact_CSVs=csvs,
    new_statistical_units=0,old_long_failures_reclassified=False,source_manifest_sha256=sha(root/'evidence/bounded_msvc4_source_freeze.json'),artifacts=sealed)
(folder/f'chunks/{index:03d}_AUDIT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='artifacts'},indent=2))
