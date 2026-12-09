"""Independent raw-signal, same-resource, same-task and gate audit. No controller calls."""
from pathlib import Path
import sys,json,hashlib,csv,numpy as np
from scipy.io import loadmat
from evaluate_gates import evaluate
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def close(a,b,absolute=1e-7):
    a,b=np.asarray(a),np.asarray(b)
    assert a.shape==b.shape and np.allclose(a,b,rtol=1e-10,atol=absolute,equal_nan=True)
def compare_tree(a,b):
    if isinstance(a,dict):
        assert set(a)==set(b)
        for k in a:compare_tree(a[k],b[k])
    elif isinstance(a,str):assert a==b
    else:close(a,b,0)
def raw_metrics(r):
    x=np.asarray(r['x']);assert x.shape[1]==14 and np.isfinite(x).all()
    t=np.ravel(r['t']);dt=float(r['cfg']['numerics']['Ts']);n=len(t)-1
    p=r['cfg']['plant'];N=np.asarray(p['N']);theta=x[:,[0,4,8]];omega=x[:,[1,5,9]]
    id_=x[:,[2,6,10]];iq=x[:,[3,7,11]];beta=x[:,-2];nu=x[:,-1]
    tau=p['k']*(theta/N-beta[:,None])+p['c']*(omega/N-nu[:,None])
    Te=1.5*p['p']*(p['psi']*iq+(p['Ld']-p['Lq'])*id_*iq)
    close(tau,r['tau']);close(Te,r['Te']);close(beta,r['beta']);close(nu,r['beta_dot'])
    current=np.hypot(id_,iq);capacity=np.asarray(r['capacity_true'])
    assert np.max(abs(r['iq_ref'])-capacity[:-1])<1e-8
    assert np.max(np.hypot(r['Ud'],r['Uq']))<=p['Udc']/np.sqrt(3)+1e-8
    rho=r['capacity_reported']/np.maximum(np.sum(r['capacity_reported'],axis=1,keepdims=True),np.finfo(float).eps)
    share=tau-rho*tau.sum(axis=1,keepdims=True)
    excess=np.maximum(abs(tau)-float(r['cfg']['w3_eval_limit_Nm']),0);angle=(beta-r['beta_ref'])*180/np.pi
    refend=r['cfg']['scenario']['reference_start']+r['cfg']['scenario']['reference_duration']
    ok=(abs(angle)<=.05)&(abs(nu*180/np.pi)<=.05)
    tail_candidates=np.flatnonzero(t>=refend);start=int(tail_candidates[0]);bad=np.flatnonzero((t>=refend)&~ok)
    if len(bad):start=max(start,int(bad[-1])+1)
    tail=bool(start<len(t) and t[-1]-t[start]>=.2)
    after=ok[:-1]&(t[:-1]>=refend);edges=np.diff(np.r_[False,after,False].astype(int));starts=np.flatnonzero(edges==1);ends=np.flatnonzero(edges==-1)-1
    completed=bool(np.any((ends-starts+1)*dt>=.2))
    power=np.asarray(r['sampled_power'])[:-1]
    electrical=1.5*np.sum(r['Ud']*id_[:-1]+r['Uq']*iq[:-1],axis=1)
    losses=1.5*np.sum(p['Rs']*(id_[:-1]**2+iq[:-1]**2),axis=1)+np.sum(p['b']*omega[:-1]**2,axis=1)+np.sum(p['c']*(omega[:-1]/N-nu[:-1,None])**2,axis=1)+p['bbeta']*nu[:-1]**2
    close(power[:,0],electrical,1e-6);close(power[:,1],losses,1e-6);close(power[:,2],r['load'][:-1]*nu[:-1],1e-6)
    energy=dict(signed_AC_J=float(electrical.sum()*dt),positive_AC_J=float(np.maximum(electrical,0).sum()*dt),AC_return_J=float(-np.minimum(electrical,0).sum()*dt),losses_J=float(losses.sum()*dt),stored_change_J=float(r['energy'][-1]-r['energy'][0]),load_work_J=float((r['load'][:-1]*nu[:-1]).sum()*dt))
    energy['left_sample_energy_residual_J']=energy['signed_AC_J']-energy['losses_J']-energy['stored_change_J']-energy['load_work_J']
    keep=t>=.05
    for event in np.atleast_2d(r['cfg']['scenario']['capacity_schedule'])[1:,0]:keep&=~((t>=event)&(t<event+.01))
    current_failure=bool(np.maximum(current-capacity,0)[keep].max()>=2)
    voltage_failure=bool(np.hypot(r['Ud'],r['Uq']).max()>p['Udc']/np.sqrt(3)+1e-8)
    speed_failure=bool(abs(omega).max()*30/np.pi>=600)
    tracking_failure=bool(abs(angle).max()>=3 or np.sqrt(np.mean(angle[t>=t[-1]-1]**2))>=.2)
    motion=r['motion'];motion=[motion] if isinstance(motion,dict) else motion
    fallback=sum(bool(d['fallback']) for d in motion)>0
    requested=np.array([d['U_requested'] for d in motion]);received=r['capacity_reported'][::10][:len(motion)]
    nominal_gain=np.asarray(r['cfg']['controller']['N'])*np.asarray(r['cfg']['controller']['Kt'])
    assert np.max(abs(requested)-received*nominal_gain)<1e-5
    close(r['iq_ref_requested'][::10]*nominal_gain,requested,1e-5)
    failure=current_failure or voltage_failure or speed_failure or tracking_failure or fallback
    metrics=dict(tau_peak_Nm=float(abs(tau).max()),angle_rmse_deg=float(np.sqrt(np.mean(angle**2))),current_peak_A=float(current.max()),capacity_share_rms_Nm=float(np.sqrt(np.mean(share**2))),minimum_blade_speed_deg_s=float(nu.min()*180/np.pi),reverse_duration_s=float(np.sum(nu[:-1]<-.05*np.pi/180)*dt),common_excess_integral_Nms=float(excess[:-1].sum()*dt),common_excess_any_branch_s=float(np.any(excess[:-1]>1e-6,axis=1).sum()*dt),tail_settled_observed=int(tail),completion_observed=int(completed),current_failure=int(current_failure),voltage_failure=int(voltage_failure),speed_failure=int(speed_failure),tracking_failure=int(tracking_failure),failure=int(failure),legacy_software_failure=int(failure))
    return metrics,energy
def audit(stage,variant,expected_cases,tolerancefile=None,baseline_stages=None):
    dirs=[stage]+(baseline_stages or [])
    paths={}
    for directory in dirs:
        for path in (ROOT/'results'/directory).glob('*.mat'):
            if '.tmp.' in path.name:continue
            name=path.stem
            if '__window_cost' not in name and not name.endswith('__'+variant):continue
            assert name not in paths,name;paths[name]=path
    rows=[];energies=[];checks=0
    cases=sorted({n.split('__')[0] for n in paths if n.endswith('__'+variant)})
    assert len(cases)==expected_cases,(stage,len(cases),expected_cases)
    for case in cases:
        pair=[]
        for method in ['window_cost',variant]:
            path=paths[case+'__'+method];done=json.loads(path.with_suffix('.DONE.json').read_text(encoding='utf-8-sig'))
            assert sha(path)==done['sha256'],path
            mat=loadmat(path,simplify_cells=True);r=mat['r'];row=mat['row'];metrics,energy=raw_metrics(r)
            for key,value in metrics.items():
                close(np.asarray(value),np.asarray(float(row[key])),1e-6 if 'Nm' in key else 1e-10);checks+=1
            row=dict(row,**metrics);rows.append(row);pair.append(r)
            energies.append(dict(case_id=case,variant=method,**energy))
        for key in ['plant','controller','scenario','measurement','numerics']:
            compare_tree(pair[0]['cfg'][key],pair[1]['cfg'][key]);checks+=1
        close(pair[0]['beta_ref'],pair[1]['beta_ref'],0);checks+=1
        close(pair[0]['measurements']-pair[0]['x'],pair[1]['measurements']-pair[1]['x'],1e-10);checks+=1
    tolerance=json.loads((ROOT/tolerancefile).read_text(encoding='utf-8')) if tolerancefile else None
    decision=evaluate(rows,variant,tolerance)
    report=dict(status='INDEPENDENT_RAW_SIGNAL_AUDIT_PASS',stage=stage,paired_tasks=len(cases),raw_trajectories=2*len(cases),independent_checks=checks,resources_tasks_noise_identical=True,raw_metrics_match=True,decision=decision,independent_validation=stage=='validation')
    (ROOT/'reports'/f'{stage}_independent.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    with (ROOT/'reports'/f'{stage}_energy.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(energies[0]));w.writeheader();w.writerows(energies)
    print(json.dumps({k:v for k,v in report.items() if k!='decision'},indent=2));print(json.dumps({k:v for k,v in decision.items() if k!='case_details'},indent=2))
if __name__=='__main__':
    stage=sys.argv[1];variant=sys.argv[2];count=int(sys.argv[3]);tol=sys.argv[4] if len(sys.argv)>4 and sys.argv[4]!='none' else None
    baseline=sys.argv[5:] or None
    audit(stage,variant,count,tol,baseline)
