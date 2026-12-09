"""Independent new40 forecast reconstruction, interval containment and raw audit."""
from pathlib import Path
import json,csv,hashlib,math,sys
import numpy as np
from scipy.io import loadmat
from scipy.signal import lfilter
from independent_validation import raw_metrics,close
from study_monitor import model,numeric_parameters
root=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
def verify():
    for f in read(root/'evidence/msvc_combined_source_freeze.json')['files']:assert sha(root/f['path'])==f['sha256'],f['path']
verify()
if len(sys.argv)>1 and sys.argv[1]=='preflight':print('OUTER_INTERVAL_SOURCE_FREEZE_VERIFIED');raise SystemExit(0)
spec=read(root/'config/outer_interval_study_protocol.json');m=read(root/'config/monitor_config.json')
files=sorted((root/'results/fresh_outer_interval_msvc').glob('*.mat'));assert len(files)==40
assert read(root/'evidence/outer_interval_msvc_numerical_done.json')['tasks']==40
metrics=forecast_checks=interval_checks=windows_count=0;sealed=[];node_rows=[];domain=[];tasks=[];maximum_forecast_difference=0.
for file in files:
    assert read(file.with_suffix('.DONE.json'))['external_hash_pending']
    z=loadmat(file,simplify_cells=True);r=z['r'];row=z['row'];case=str(row['case_id']);cohort='random' if case.startswith('R') else 'stress'
    assert case[0] in 'RQ';index=int(case[1:]);base=spec['random_seed_base'] if cohort=='random' else spec['stress_seed_base']
    assert r['cfg']['sample']['seed']==base+index and r['cfg']['measurement']['seed']==base*1000+index
    assert r['cfg']['sample']['split']=='independent_outer_interval' and len(r['motion'])==6000
    values,_=raw_metrics(r)
    for key,value in values.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);metrics+=1
    tasks.append(dict(case_id=case,cohort=cohort,completion=int(values['completion_observed']),tail=int(values['tail_settled_observed']),failure=int(values['failure'])))
    P=numeric_parameters(r['cfg']['controller']);nodes=model(P,m['nodes_s']);Y=np.asarray(r['measurements'],dtype=float)[:-1:10];motion=r['motion']
    tau=np.array([d['estimated_branch_torque'] for d in motion]);U=np.array([d['U_requested'] for d in motion]);M=np.array([d['g1_predictor_load_Nm'] for d in motion]);ctx=np.array([int(d['w4_context']) for d in motion]);assert np.isin(ctx,[1,2]).all()
    relative=Y[:,[1,5,9]]/P['N']-Y[:,13,None]
    elastic=P['k']*(Y[:,[0,4,8]]/P['N']-Y[:,12,None])+P['c']*relative;alpha=np.exp(-P['observer_bandwidth']*.001);lp=np.empty_like(elastic)
    for branch in range(3):lp[:,branch]=lfilter([1-alpha],[1,-alpha],elastic[:,branch],zi=[alpha*elastic[0,branch]])[0]
    dx=m['weight']*(elastic-lp)/P['k'];Ua=P['N']*1.5*P['p']*(P['psi']*Y[:,[3,7,11]]+(P['Ld']-P['Lq'])*Y[:,[2,6,10]]*Y[:,[3,7,11]])
    X=np.column_stack([Y[:,12,None]+(tau-P['c']*relative)/P['k'],Y[:,12],Y[:,[1,5,9]]/P['N'],Y[:,13],Ua])
    legacy=np.stack([d['b_node_predictions'] for d in motion]);point=np.stack([d['g4_monitor_predictions'] for d in motion]);lower=np.stack([d['g4_outer_lower_Nm'] for d in motion]);upper=np.stack([d['g4_outer_upper_Nm'] for d in motion])
    legacy_margin=np.array([[m['expanded_legacy_margins_Nm'][str(c)][str(h)] for h in m['nodes_s']] for c in ctx]);tight_margin=np.array([[m['margins_Nm'][str(c)][str(h)] for h in m['nodes_s']] for c in ctx])
    expected_lower=np.minimum(legacy-legacy_margin[:,None,:],point-tight_margin[:,None,:]);expected_upper=np.maximum(legacy+legacy_margin[:,None,:],point+tight_margin[:,None,:])
    np.testing.assert_array_equal(lower,expected_lower);np.testing.assert_array_equal(upper,expected_upper);interval_checks+=2*lower.size
    assert np.all(lower<=legacy-legacy_margin[:,None,:]) and np.all(upper>=legacy+legacy_margin[:,None,:])
    assert np.all(lower<=point-tight_margin[:,None,:]) and np.all(upper>=point+tight_margin[:,None,:])
    for j,(F,B,E) in enumerate(nodes):
        fl=X@F.T+U@B.T+M[:,None]*E;fc=fl+dx@F[:,:3].T
        difference=max(float(abs(fl-legacy[:,:,j]).max()),float(abs(fc-point[:,:,j]).max()));maximum_forecast_difference=max(maximum_forecast_difference,difference)
        assert difference<1e-4;forecast_checks+=fl.size+fc.size
    directory=root/'results/fresh_outer_interval_msvc_windows';archive=directory/file.name;data=loadmat(archive,simplify_cells=True,variable_names=['windows'])['windows'];windows=[data] if isinstance(data,dict) else list(data)
    windows_count+=len(windows);old=rows(directory/(file.stem+'_legacy_errors.csv'));new=rows(directory/(file.stem+'_monitor_errors.csv'));features=rows(directory/(file.stem+'_features.csv'))
    assert len(old)==len(new)==5*len(windows) and len(features)==len(windows)
    feature_map={f"{float(f['start_s']):.9f}":f for f in features}
    for wi,w in enumerate(windows):
        t0=float(w['start_s']);mi=round(t0/.001);actual=np.asarray(w['actual_tau_Nm']);held=np.asarray(w['held_tau_Nm']);assert held.shape==(301,3)
        np.testing.assert_allclose(held[[round(h/.0001) for h in m['nodes_s']]].T,actual,rtol=0,atol=1e-7)
        np.testing.assert_allclose(w['held_U_Nm'],U[mi],rtol=0,atol=1e-8)
        f=feature_map[f'{t0:.9f}'];limits=m['observed_feature_domains'][str(ctx[mi])];outside=[];unknown=[]
        for name,bound in limits.items():
            value=float(f[name]) if f[name] else float('nan')
            if bound is None or not math.isfinite(value):unknown.append(name)
            elif not bound['expanded_min']<=value<=bound['expanded_max']:outside.append(name)
        domain.append(dict(case_id=case,start_s=t0,context=int(ctx[mi]),outside=';'.join(outside),unavailable=';'.join(unknown)))
        for j,h in enumerate(m['nodes_s']):
            eo=actual[:,j]-legacy[mi,:,j];en=actual[:,j]-point[mi,:,j];rr=old[5*wi+j];nn=new[5*wi+j]
            for branch in range(3):
                assert abs(float(rr[f'error_{branch+1}_Nm'])-eo[branch])<1e-4 and abs(float(nn[f'error_{branch+1}_Nm'])-en[branch])<1e-4
            row2=dict(case_id=case,cohort=cohort,start_s=t0,node_s=h,context=int(ctx[mi]),legacy_miss=bool(np.any(abs(eo)>legacy_margin[mi,j]+.02)),complementary_miss=bool(np.any(abs(en)>tight_margin[mi,j]+.02)),
                outer_miss=bool(np.any((actual[:,j]<lower[mi,:,j]-.02)|(actual[:,j]>upper[mi,:,j]+.02))),legacy_squared_error_mean=float(np.mean(eo**2)),complementary_squared_error_mean=float(np.mean(en**2)),
                legacy_full_width_Nm=float(2*legacy_margin[mi,j]),complementary_full_width_Nm=float(2*tight_margin[mi,j]),outer_full_width_mean_Nm=float(np.mean(upper[mi,:,j]-lower[mi,:,j])))
            for branch in range(3):row2[f'actual_{branch+1}_Nm']=float(actual[branch,j]);row2[f'outer_lower_{branch+1}_Nm']=float(lower[mi,branch,j]);row2[f'outer_upper_{branch+1}_Nm']=float(upper[mi,branch,j])
            node_rows.append(row2)
    for artifact in [file,file.with_suffix('.DONE.json'),archive,archive.with_suffix('.DONE.json'),*[directory/(file.stem+s) for s in ['_legacy_errors.csv','_monitor_errors.csv','_features.csv']]]:
        sealed.append(dict(path=str(artifact.relative_to(root)),sha256=sha(artifact),bytes=artifact.stat().st_size))
    print('OUTER_INTERVAL_AUDIT',case,flush=True)
verify();summaries=[]
for cohort in ['random','stress','all']:
    rr=[r for r in node_rows if cohort=='all' or r['cohort']==cohort];tt=[t for t in tasks if cohort=='all' or t['cohort']==cohort]
    legacy_rms=math.sqrt(np.mean([r['legacy_squared_error_mean'] for r in rr]));new_rms=math.sqrt(np.mean([r['complementary_squared_error_mean'] for r in rr]))
    width=lambda key:float(np.mean([r[key] for r in rr]))
    summaries.append(dict(cohort=cohort,tasks=len(tt),windows=len(rr)//5,node_rows=len(rr),legacy_expanded_misses=sum(r['legacy_miss'] for r in rr),complementary_tight_misses=sum(r['complementary_miss'] for r in rr),outer_misses=sum(r['outer_miss'] for r in rr),
        legacy_RMS_Nm=legacy_rms,complementary_RMS_Nm=new_rms,point_RMS_reduction_percent=100*(1-new_rms/legacy_rms),legacy_mean_full_width_Nm=width('legacy_full_width_Nm'),complementary_mean_full_width_Nm=width('complementary_full_width_Nm'),outer_mean_full_width_Nm=width('outer_full_width_mean_Nm'),
        outer_width_increase_over_legacy_percent=100*(width('outer_full_width_mean_Nm')/width('legacy_full_width_Nm')-1),completion=sum(t['completion'] for t in tt),tail=sum(t['tail'] for t in tt),physical_failures=sum(t['failure'] for t in tt)))
for name,content in [('outer_interval_msvc_node_audit.csv',node_rows),('outer_interval_msvc_domain_audit.csv',domain)]:
    with (root/'reports'/name).open('w',newline='',encoding='utf-8-sig') as f:w=csv.DictWriter(f,fieldnames=list(content[0]));w.writeheader();w.writerows(content)
result=dict(status='NEW40_OUTER_INTERVAL_NUMERICAL_AUDIT_COMPLETE_PENDING_ACTUAL_PRODUCER_EXIT',new_independent_tasks=40,old56_reused_as_new_validation=False,
    independent_raw_metric_checks=metrics,independent_causal_forecast_scalar_checks=forecast_checks,exact_outer_interval_endpoint_checks=interval_checks,maximum_forecast_reconstruction_difference_Nm=maximum_forecast_difference,
    held_windows=windows_count,summaries=summaries,zero_observed_outer_miss_target_met=summaries[-1]['outer_misses']==0,
    confirmed_feature_range_exit_windows=sum(bool(r['outside']) for r in domain),unavailable_feature_windows=sum(bool(r['unavailable']) for r in domain),
    empirical_five_nodes_only=True,continuous_or_probability_safety_certificate=False,control_actor_changed=False,paired_control_performance_validation=False,
    sealed_artifacts=sealed,misses=[r for r in node_rows if r['outer_miss']])
(root/'reports/outer_interval_msvc_independent40_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ['sealed_artifacts','misses']},indent=2))
