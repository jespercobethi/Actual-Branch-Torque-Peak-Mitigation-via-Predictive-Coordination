"""Causal complementary torque initialization; old V80 is observed calibration here."""
from pathlib import Path
from collections import defaultdict
import json,csv,hashlib,numpy as np
from scipy.io import loadmat
from scipy.linalg import expm
from scipy.signal import lfilter
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
def numeric_parameters(P):
    # MATLAB may store exact-integer-valued doubles using compact uint arrays.
    # Cast before powers/signs to prevent uint16 overflow at600**2.
    return {k:np.asarray(v,dtype=float) if isinstance(v,np.ndarray) else float(v) if isinstance(v,(int,float,np.number,bool)) else v for k,v in P.items()}
def model(P,hs,return_base=False):
    P=numeric_parameters(P)
    k=np.asarray(P['k']);c=np.asarray(P['c']);mass=np.diag(np.r_[P['J']*P['N']**2,P['Jbeta']])
    K=np.block([[np.diag(k),-k[:,None]],[-k[None,:],np.array([[sum(k)]])]])
    C=np.block([[np.diag(c),-c[:,None]],[-c[None,:],np.array([[sum(c)]])]])+np.diag(np.r_[P['b']*P['N']**2,P['bbeta']])
    A=np.zeros((11,11));A[:4,4:8]=np.eye(4);A[4:8,:4]=-np.linalg.solve(mass,K);A[4:8,4:8]=-np.linalg.solve(mass,C)
    A[4:8,8:]=np.linalg.solve(mass,np.r_[np.eye(3),np.zeros((1,3))]);A[8:,8:]=-P['current_bandwidth']*np.eye(3)
    B=np.zeros((11,3));B[8:]=P['current_bandwidth']*np.eye(3);E=np.r_[np.zeros(4),np.linalg.solve(mass,[0,0,0,-1]),np.zeros(3)][:,None]
    aug=np.zeros((15,15));aug[:11,:11]=A;aug[:11,11:14]=B;aug[:11,14:]=E
    Ct=np.c_[np.diag(k),-k,np.diag(c),-c,np.zeros((3,3))]
    data=[]
    for h in hs:
        F=expm(aug*h);data.append((Ct@F[:11,:11],Ct@F[:11,11:14],(Ct@F[:11,14:]).ravel()))
    return (A,B,E,Ct) if return_base else data
def run():
    plan=dict(role='Observed-only predictor calibration; old validation results are not reused as new independent validation',
        fusion_weights=[0,.5,1],selection='Minimize RMS residual normalized by baseline node RMS, subject to no increase in maximum absolute residual; prefer smaller weight on ties',
        margin_rule='Same1.10 times calibration maximum absolute residual by context/node, using all old K24,V80 and observed S16 if available',
        fresh_audit=dict(random_tasks=40,random_base=3384300,stress_tasks=16,stress_base=3384400),controller_actions_unchanged=True,
        full_G1_primary_80_not_reclaimed_from_this_monitor_audit=True)
    (ROOT/'config/monitor_study_protocol.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
    hs=[.001,.005,.01,.02,.03];rows=[];verified=0;maxdiff=0.
    sources=[]
    for stage in ['calibration','validation']:
        for file in sorted((OLD/f'results/{stage}_windows').glob('*__blade_handoff_errors.csv')):
            sources.append((OLD/f'results/{stage}'/(file.name.replace('_errors.csv','.mat')),file,'observed_'+stage))
    extra=ROOT/'results/expanded_cal_stress_windows'
    if extra.exists():
        for file in sorted(extra.glob('*__blade_handoff_errors.csv')):
            sources.append((OLD/'results/stress'/(file.name.replace('_errors.csv','.mat')),file,'observed_stress'))
    for number,(path,errors,role) in enumerate(sources,1):
        r=loadmat(path,simplify_cells=True)['r'];P=numeric_parameters(r['cfg']['controller']);nodes=model(P,hs);motions=r['motion'];Y=np.asarray(r['measurements'])[:-1:10]
        elastic=P['k']*(Y[:,[0,4,8]]/P['N']-Y[:,12,None])+P['c']*(Y[:,[1,5,9]]/P['N']-Y[:,13,None])
        alpha=np.exp(-P['observer_bandwidth']*.001);lp=np.empty_like(elastic)
        for branch in range(3):lp[:,branch]=lfilter([1-alpha],[1,-alpha],elastic[:,branch],zi=[alpha*elastic[0,branch]])[0]
        table=list(csv.DictReader(errors.open(encoding='utf-8-sig')))
        for row in table:
            mi=round(float(row['start_s'])/.001);j=next(i for i,h in enumerate(hs) if abs(h-float(row['node_s']))<1e-12)
            d=motions[mi];y=Y[mi];tau=np.asarray(d['estimated_branch_torque']);rel=y[[1,5,9]]/P['N']-y[13]
            Ua=P['N']*1.5*P['p']*(P['psi']*y[[3,7,11]]+(P['Ld']-P['Lq'])*y[[2,6,10]]*y[[3,7,11]])
            x=np.r_[y[12]+(tau-P['c']*rel)/P['k'],y[12],y[[1,5,9]]/P['N'],y[13],Ua]
            F,B,E=nodes[j];pred=F@x+B@np.asarray(d['U_requested'])+E*d['g1_predictor_load_Nm'];stored=np.asarray(d['b_node_predictions'])[:,j]
            diff=float(abs(pred-stored).max());assert diff<1e-4,(path.name,row['start_s'],diff);maxdiff=max(maxdiff,diff);verified+=1
            delta=F[:,:3]@((elastic[mi]-lp[mi])/P['k']);old_error=np.array([float(row[f'error_{b}_Nm']) for b in [1,2,3]])
            for weight in plan['fusion_weights']:
                error=old_error-weight*delta;rows.append(dict(case_id=row['case_id'],role=role,weight=weight,context=int(row['context']),start_s=float(row['start_s']),node_s=hs[j],
                    error_1_Nm=error[0],error_2_Nm=error[1],error_3_Nm=error[2],max_abs_error_Nm=float(abs(error).max())))
        (ROOT/'evidence/monitor_study_progress.json').write_text(json.dumps(dict(completed=number,total=len(sources),current=path.name)),encoding='utf-8')
    groups=defaultdict(list)
    for row in rows:groups[row['weight']].append(row)
    summaries=[];baseline_node_rms={h:np.sqrt(np.mean([float(r[f'error_{b}_Nm'])**2 for r in groups[0] if r['node_s']==h for b in [1,2,3]])) for h in hs}
    base_max=max(r['max_abs_error_Nm'] for r in groups[0])
    for weight,rr in groups.items():
        normalized=[(float(r[f'error_{b}_Nm'])/baseline_node_rms[r['node_s']])**2 for r in rr for b in [1,2,3]]
        summaries.append(dict(weight=weight,normalized_RMS=float(np.sqrt(np.mean(normalized))),max_abs_error_Nm=max(r['max_abs_error_Nm'] for r in rr),max_not_increased=max(r['max_abs_error_Nm'] for r in rr)<=base_max+1e-8))
    eligible=[s for s in summaries if s['max_not_increased']];chosen=min(eligible,key=lambda s:(s['normalized_RMS'],s['weight']))
    selected=[r for r in rows if r['weight']==chosen['weight']];margins={str(context):{str(h):1.1*max(r['max_abs_error_Nm'] for r in selected if r['context']==context and r['node_s']==h) for h in hs} for context in [1,2]}
    with (ROOT/'reports/monitor_observed_residuals.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    report=dict(status='CAUSAL_MONITOR_SELECTED_FROM_OBSERVED_DATA_ONLY',source_trajectories=len(sources),legacy_node_reconstructions=verified,legacy_max_reconstruction_difference_Nm=maxdiff,
        candidates=summaries,selected=chosen,margins_Nm=margins,raw_actuals_basis='Old independent held-node artifact readback; monitor residual is old residual minus causal forecast change',
        fresh_outcomes_accessed=False,deterministic_safety_certificate=False)
    (ROOT/'reports/monitor_study.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':run()
