"""Independent raw physics, causal forecast reconstruction and frozen bound audit."""
from pathlib import Path
from collections import defaultdict
import json,csv,hashlib,math,numpy as np
from scipy.io import loadmat
from scipy.signal import lfilter
from independent_validation import raw_metrics,close
from study_monitor import model,numeric_parameters
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def csvrows(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
def run():
    assert read('evidence/readback_matlab_done.json')['tasks']==56
    assert read('evidence/fresh_monitor_process.json')['actual_exit_code']!=0
    assert read('evidence/fresh_monitor_supported_process.json')['actual_exit_code']!=0
    for item in read('evidence/monitor_frozen.json')['files']:assert sha(ROOT/item['path'])==item['sha256'],item['path']
    m=read('config/monitor_config.json');cases=sorted((ROOT/'results/fresh_monitor').glob('*.mat'));assert len(cases)==56
    node_rows=[];domain_rows=[];raw_checks=0;forecast_checks=0;max_forecast_difference=0.;raw_failures=[];task_rows=[];all_windows=0
    for number,path in enumerate(cases,1):
        done=json.loads(path.with_suffix('.DONE.json').read_text(encoding='utf-8-sig'));assert sha(path)==done['sha256']
        z=loadmat(path,simplify_cells=True);r=z['r'];row=z['row'];metrics,energy=raw_metrics(r)
        for key,value in metrics.items():close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);raw_checks+=1
        if metrics['failure'] or not metrics['tail_settled_observed']:raw_failures.append(row['case_id'])
        task_rows.append(dict(case_id=row['case_id'],cohort=row['monitor_cohort'],completion=metrics['completion_observed'],tail=metrics['tail_settled_observed'],failure=metrics['failure']))
        case=row['case_id'];base=m['independent_random_base'] if case[0]=='W' else m['independent_stress_base'];index=int(case[1:])
        assert r['cfg']['sample']['seed']==base+index and r['cfg']['measurement']['seed']==base*1000+index
        P=numeric_parameters(r['cfg']['controller']);nodes=model(P,m['nodes_s']);Y=np.asarray(r['measurements'])[:-1:10]
        elastic=P['k']*(Y[:,[0,4,8]]/P['N']-Y[:,12,None])+P['c']*(Y[:,[1,5,9]]/P['N']-Y[:,13,None]);lp=np.empty_like(elastic);alpha=np.exp(-P['observer_bandwidth']*.001)
        for branch in range(3):lp[:,branch]=lfilter([1-alpha],[1,-alpha],elastic[:,branch],zi=[alpha*elastic[0,branch]])[0]
        directory=ROOT/'results/fresh_monitor_windows';label=path.stem;archive=directory/path.name;receipt=read(str(archive.with_suffix('.DONE.json').relative_to(ROOT)))
        assert sha(archive)==receipt['mat_sha256'] and done['sha256']==receipt['source_mat_sha256']
        data=loadmat(archive,simplify_cells=True,variable_names=['windows'])['windows'];windows=[data] if isinstance(data,dict) else list(data);all_windows+=len(windows)
        oldrows=csvrows(directory/f'{label}_legacy_errors.csv');newrows=csvrows(directory/f'{label}_monitor_errors.csv');features=csvrows(directory/f'{label}_features.csv')
        key=lambda d:(f"{float(d['start_s']):.9f}",float(d['node_s']))
        oldmap={key(d):d for d in oldrows};newmap={key(d):d for d in newrows};assert len(oldmap)==len(newmap)==len(windows)*5
        domain={}
        for f in features:
            context=str(int(f['context']));limits=m['observed_feature_domains'][context];outside=[];unknown=[]
            for column,bound in limits.items():
                value=float(f[column]) if f[column] else float('nan')
                if bound is None or not math.isfinite(value):unknown.append(column)
                elif not bound['expanded_min']<=value<=bound['expanded_max']:outside.append(column)
            domain[f"{float(f['start_s']):.9f}"]=dict(outside=outside,unknown=unknown)
            domain_rows.append(dict(case_id=case,start_s=float(f['start_s']),context=int(context),outside=';'.join(outside),unavailable=';'.join(unknown)))
        for w in windows:
            mi=round(float(w['start_s'])/.001);d=r['motion'][mi];y=Y[mi];tau=np.asarray(d['estimated_branch_torque']);rel=y[[1,5,9]]/P['N']-y[13]
            Ua=P['N']*1.5*P['p']*(P['psi']*y[[3,7,11]]+(P['Ld']-P['Lq'])*y[[2,6,10]]*y[[3,7,11]])
            x=np.r_[y[12]+(tau-P['c']*rel)/P['k'],y[12],y[[1,5,9]]/P['N'],y[13],Ua]
            correction=m['weight']*(elastic[mi]-lp[mi])/P['k'];actual=np.asarray(w['actual_tau_Nm']);held=np.asarray(w['held_tau_Nm']);assert held.shape==(301,3)
            np.testing.assert_allclose(held[[round(h/.0001) for h in m['nodes_s']]].T,actual,rtol=0,atol=1e-7)
            for j,h in enumerate(m['nodes_s']):
                F,B,E=nodes[j];legacy=F@x+B@d['U_requested']+E*d['g1_predictor_load_Nm'];new=legacy+F[:,:3]@correction
                stored=np.asarray(d['g4_monitor_predictions'])[:,j];diff=float(abs(new-stored).max());assert diff<1e-4;max_forecast_difference=max(max_forecast_difference,diff)
                k=(f"{float(w['start_s']):.9f}",h);rr=newmap[k];oo=oldmap[k]
                olderr=actual[:,j]-legacy;newerr=actual[:,j]-new
                np.testing.assert_allclose(newerr,[float(rr[f'error_{b}_Nm']) for b in [1,2,3]],rtol=0,atol=1e-4)
                np.testing.assert_allclose(olderr,[float(oo[f'error_{b}_Nm']) for b in [1,2,3]],rtol=0,atol=1e-4)
                context=str(int(rr['context']));bound=m['margins_Nm'][context][str(h)];oldbound=m['historical_K24_legacy_margins_Nm'][context][str(h)];expanded=m['expanded_legacy_margins_Nm'][context][str(h)]
                node_rows.append(dict(case_id=case,cohort=row['monitor_cohort'],start_s=float(w['start_s']),context=int(context),node_s=h,
                    legacy_error_Nm=float(abs(olderr).max()),monitor_error_Nm=float(abs(newerr).max()),monitor_squared_error_sum_Nm2=float(newerr@newerr),legacy_squared_error_sum_Nm2=float(olderr@olderr),
                    frozen_monitor_margin_Nm=bound,monitor_covered=int(abs(newerr).max()<=bound+1e-7),legacy_K24_covered=int(abs(olderr).max()<=oldbound+1e-7),legacy_expanded_covered=int(abs(olderr).max()<=expanded+1e-7),
                    confirmed_in_domain=int(not domain[k[0]]['outside'] and not domain[k[0]]['unknown'])))
                forecast_checks+=9
        (ROOT/'evidence/numerical_monitor_independent_progress.json').write_text(json.dumps(dict(completed=number,total=56)),encoding='utf-8')
    def dump(name,rows):
        with (ROOT/'reports'/name).open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    dump('numerical_monitor_node_audit.csv',node_rows);dump('numerical_monitor_domain_audit.csv',domain_rows)
    summaries=[]
    for cohort in ['random','stress','all']:
        rr=[r for r in node_rows if cohort=='all' or r['cohort']==cohort];tt=[r for r in task_rows if cohort=='all' or r['cohort']==cohort]
        case_set={r['case_id'] for r in rr};miss={r['case_id'] for r in rr if not r['monitor_covered']}
        rms_old=math.sqrt(sum(r['legacy_squared_error_sum_Nm2'] for r in rr)/(3*len(rr)));rms_new=math.sqrt(sum(r['monitor_squared_error_sum_Nm2'] for r in rr)/(3*len(rr)))
        summaries.append(dict(cohort=cohort,tasks=len(case_set),node_rows=len(rr),monitor_misses=sum(not r['monitor_covered'] for r in rr),legacy_K24_misses=sum(not r['legacy_K24_covered'] for r in rr),legacy_expanded_misses=sum(not r['legacy_expanded_covered'] for r in rr),
            all_nodes_covered_trajectories=len(case_set-miss),monitor_RMS_Nm=rms_new,legacy_RMS_Nm=rms_old,RMS_reduction_percent=100*(1-rms_new/rms_old),
            monitor_max_error_Nm=max(r['monitor_error_Nm'] for r in rr),legacy_max_error_Nm=max(r['legacy_error_Nm'] for r in rr),completion=sum(t['completion'] for t in tt),tail=sum(t['tail'] for t in tt),failures=sum(t['failure'] for t in tt)))
    result=dict(status='NUMERICAL_ONLY_MONITOR_AUDIT_WITH_PRODUCER_EXIT_GATE_FAILED',producer_exit_gate_pass=False,producer_failed_exit_codes=[read('evidence/fresh_monitor_process.json')['actual_exit_code'],read('evidence/fresh_monitor_supported_process.json')['actual_exit_code']],tasks=56,windows=all_windows,node_rows=len(node_rows),raw_checks=raw_checks,forecast_scalar_checks=forecast_checks,
        maximum_independent_forecast_difference_Nm=max_forecast_difference,summaries=summaries,zero_uncovered_target_met=all(r['monitor_covered'] for r in node_rows),
        confirmed_range_exit_windows=sum(bool(r['outside']) for r in domain_rows),unavailable_feature_windows=sum(bool(r['unavailable']) for r in domain_rows),raw_failure_cases=raw_failures,
        all_frozen_source_hashes_verified=True,old_primary_80_performance_evidence_unchanged=True,new_monitor_deterministic_safety_certificate=False,
        caveat='This is56new one-actor prediction-audit tasks. Neither old V80 reused as calibration nor node counts are represented as new independent primary80paired control trials.')
    (ROOT/'reports/numerical_monitor_independent_audit.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result,indent=2))
if __name__=='__main__':
    try:run()
    except Exception as error:
        (ROOT/'evidence/readback_parent_failure.json').write_text(json.dumps(dict(error=str(error))),encoding='utf-8')
        raise
