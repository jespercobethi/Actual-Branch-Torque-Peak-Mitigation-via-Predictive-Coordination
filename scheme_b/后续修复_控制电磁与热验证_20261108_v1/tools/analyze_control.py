from pathlib import Path
import json,csv,hashlib,sys
import numpy as np
from scipy.io import loadmat
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
folders=['development_round1','development_round2','development_extended']
rows=[];energy=[];checks=0
for folder in folders:
    directory=ROOT/'results'/folder
    if not directory.is_dir():continue
    for path in sorted(directory.glob('*.mat')):
        if '.tmp.' in path.name:continue
        receipt=path.with_suffix('.DONE.json');assert receipt.exists(),path
        assert sha(path)==json.loads(receipt.read_text(encoding='utf-8-sig'))['sha256'],path
        mat=loadmat(path,simplify_cells=True);r=mat['r'];row=mat['row'];cfg=r['cfg'];dt=cfg['numerics']['Ts']
        x=np.asarray(r['x']);tau=np.asarray(r['tau']);beta=np.ravel(r['beta']);beta_ref=np.ravel(r['beta_ref']);velocity=np.ravel(r['beta_dot'])
        current=np.hypot(x[:,[2,6,10]],x[:,[3,7,11]])
        derived=dict(tau_peak_Nm=float(abs(tau).max()),current_peak_A=float(current.max()),angle_rmse_deg=float(np.sqrt(np.mean(((beta-beta_ref)*180/np.pi)**2))))
        for key,value in derived.items():assert abs(value-float(row[key]))<max(1e-8,1e-10*abs(value)),(path.name,key,value,row[key]);checks+=1
        motion=r['motion'];motion=[motion] if isinstance(motion,dict) else motion
        U=np.array([a['U_requested'] for a in motion]);Ub=np.array([a['repair_baseline_U_Nm'] for a in motion])
        total_res=float(np.max(abs((U-Ub).sum(axis=1))));assert total_res<1e-5
        vector=int(np.sum(np.max(abs(U-Ub),axis=1)>.02));assert vector==row['vector_intervened_updates'];checks+=2
        raw=r['sampled_power'][:-1];signed=float(np.sum(raw[:,0])*dt);draw=float(np.maximum(raw[:,0],0).sum()*dt);regen=float(-np.minimum(raw[:,0],0).sum()*dt)
        stored=float(r['energy'][-1]-r['energy'][0]);loss=float(raw[:,1].sum()*dt);load=float(raw[:,2].sum()*dt)
        assert abs(draw-regen-signed)<1e-7;checks+=1
        energy.append(dict(run=folder,case_id=row['case_id'],variant=row['variant'],signed_AC_energy_J=signed,positive_AC_draw_J=draw,AC_return_J=regen,stored_energy_change_J=stored,model_losses_J=loss,load_work_J=load,left_sample_balance_residual_J=signed-stored-loss-load,efficiency_claim_allowed=False))
        row=dict(row,run=folder,mat_sha256=sha(path),independent_total_residual_Nm=total_res)
        rows.append(row)
if '--partial' not in sys.argv:
    assert len(rows)==72,('Expected 8+8+56 trajectories',len(rows))
pairs=[]
for row in rows:
    if row['variant']=='window_cost':continue
    base=next(x for x in rows if x['case_id']==row['case_id'] and x['variant']=='window_cost' and x['run']==row['run'])
    peak=row['tau_peak_Nm']/base['tau_peak_Nm']-1
    pair=dict(run=row['run'],case_id=row['case_id'],scenario_class=int(row['scenario_class']),variant=row['variant'],peak_reduction_percent=-100*peak,raw_RMSE_change_percent=100*(row['angle_rmse_deg']/base['angle_rmse_deg']-1),current_peak_change_percent=100*(row['current_peak_A']/base['current_peak_A']-1),share_RMS_change_percent=100*(row['capacity_share_rms_Nm']/base['capacity_share_rms_Nm']-1),baseline_completion=bool(base['completion_observed']),candidate_completion=bool(row['completion_observed']),baseline_tail_settled=bool(base['tail_settled_observed']),candidate_tail_settled=bool(row['tail_settled_observed']),baseline_failure=bool(base['failure']),candidate_failure=bool(row['failure']),actual_vector_updates=int(row['vector_intervened_updates']),same_state_total_residual_Nm=row['independent_total_residual_Nm'],numeric_failures=int(row['online_minimax_numeric_failures']),peak_harm_gate=bool(peak<=.01+1e-10),rmse_harm_gate=bool(row['angle_rmse_deg']<=1.05*base['angle_rmse_deg']+1e-12),current_harm_gate=bool(row['current_peak_A']<=1.01*base['current_peak_A']+1e-9),share_harm_gate=bool(row['capacity_share_rms_Nm']<=1.05*base['capacity_share_rms_Nm']+1e-6),new_completion_loss=bool(base['completion_observed'] and not row['completion_observed']),new_tail_settling_loss=bool(base['tail_settled_observed'] and not row['tail_settled_observed']),new_failure=bool(not base['failure'] and row['failure']))
    pairs.append(pair)
for name,data in [('paired_development',pairs),('energy_ledger',energy)]:
    if data:
        with (ROOT/f'reports/{name}.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
summary=[]
for variant in ['fixed_total_minimax','task_first_minimax']:
    p=[a for a in pairs if a['variant']==variant];heavy=[a for a in p if a['scenario_class']==3]
    if not p:continue
    mean=lambda v:float(np.mean(v))
    summary.append(dict(variant=variant,paired_tasks=len(p),heavy_tasks=len(heavy),heavy_mean_peak_reduction_percent=mean([a['peak_reduction_percent'] for a in heavy]),overall_mean_paired_peak_reduction_percent=mean([a['peak_reduction_percent'] for a in p]),worst_peak_worsening_percent=max(-a['peak_reduction_percent'] for a in p),worst_RMSE_worsening_percent=max(a['raw_RMSE_change_percent'] for a in p),worst_current_worsening_percent=max(a['current_peak_change_percent'] for a in p),worst_share_worsening_percent=max(a['share_RMS_change_percent'] for a in p),new_completion_losses=sum(a['new_completion_loss'] for a in p),new_tail_settling_losses=sum(a['new_tail_settling_loss'] for a in p),new_failures=sum(a['new_failure'] for a in p),numeric_failures=sum(a['numeric_failures'] for a in p),actual_vector_updates=sum(a['actual_vector_updates'] for a in p),same_state_total_residual_max_Nm=max(a['same_state_total_residual_Nm'] for a in p),heavy_5_percent_target_met=bool(heavy and mean([a['peak_reduction_percent'] for a in heavy])>=5)))
out=dict(status='DEVELOPMENT_DIAGNOSTIC_ONLY_NOT_UNSEEN_VALIDATION',new_trajectories=len(rows),independent_metric_checks=checks,variants=summary,G1_pass=False,calibration_accessed=False,final_validation_accessed=False,latency_10000_acceptance_benchmark_complete=False,energy_efficiency_claim=False)
out['unique_development_tasks']=len({x['case_id'] for x in rows})
if '--partial' not in sys.argv:
    exact=0
    for i in range(1,5):
        name=f'D{i:03}__window_cost.mat'
        a=loadmat(ROOT/'results/development_round1'/name,simplify_cells=True)['r']
        b=loadmat(ROOT/'results/development_round2'/name,simplify_cells=True)['r']
        for field in ['x','tau','Te','Ud','Uq','iq_ref','beta','beta_dot','energy','capacity_true','measurements']:
            assert np.array_equal(a[field],b[field],equal_nan=True),(name,field);exact+=1
    out['repeated_baseline_exact_array_comparisons']=exact
(ROOT/'reports/control_development_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=True,indent=2))
