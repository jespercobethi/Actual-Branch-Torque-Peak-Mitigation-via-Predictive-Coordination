"""Preregistered paired whole-task bootstrap; descriptive, never a gate substitute."""
from pathlib import Path
import csv,json,sys,numpy as np
ROOT=Path(__file__).resolve().parents[1]
def run(stage):
    plan=json.loads((ROOT/'config/descriptive_statistics_plan.json').read_text(encoding='utf-8'))
    audit=json.loads((ROOT/f'reports/{stage}_independent.json').read_text(encoding='utf-8'))
    assert audit['resources_tasks_noise_identical'] and audit['raw_metrics_match']
    rows=list(csv.DictReader((ROOT/f'results/{stage}/summary.csv').open(encoding='utf-8-sig')))
    variant=audit['decision']['variant'];base={r['case_id']:r for r in rows if r['variant']=='window_cost'}
    candidate=sorted([r for r in rows if r['variant']==variant],key=lambda r:r['case_id'])
    assert len(candidate)==audit['paired_tasks'] and len(base)==len(candidate)
    classes=np.array([int(float(r['scenario_class'])) for r in candidate])
    rng=np.random.default_rng(plan['bootstrap']['seed']);reps=plan['bootstrap']['replicates']
    strata=[np.flatnonzero(classes==k) for k in np.unique(classes)]
    indices=np.concatenate([rng.choice(s,size=(reps,len(s)),replace=True) for s in strata],axis=1)
    heavy=np.flatnonzero(classes==3);heavy_indices=rng.choice(heavy,size=(reps,len(heavy)),replace=True)
    bp=np.array([float(base[r['case_id']]['tau_peak_Nm']) for r in candidate]);cp=np.array([float(r['tau_peak_Nm']) for r in candidate])
    effect=100*(1-cp[heavy].mean()/bp[heavy].mean())
    boot=100*(1-cp[heavy_indices].mean(axis=1)/bp[heavy_indices].mean(axis=1))
    primary=dict(estimate_percent=float(effect),paired_heavy_tasks=len(heavy),percentile_95_CI=list(map(float,np.quantile(boot,[.025,.975]))),gate_uses_point_estimate_only=True)
    metrics=[];paired=[]
    for key in plan['metrics']:
        a=np.array([float(base[r['case_id']][key]) for r in candidate]);b=np.array([float(r[key]) for r in candidate])
        finite=np.isfinite(a)&np.isfinite(b)
        times=key in ['completion_confirmed_s','tail_settled_confirmed_s']
        flag='completion_observed' if key=='completion_confirmed_s' else 'tail_settled_observed'
        if times:
            af=np.array([int(float(base[r['case_id']][flag])) for r in candidate],dtype=bool)
            bf=np.array([int(float(r[flag])) for r in candidate],dtype=bool);finite&=af&bf
        difference=b-a
        sampled=difference[indices]
        mask=finite[indices];counts=mask.sum(axis=1)
        valid=counts>0
        means=np.where(mask,sampled,0).sum(axis=1)[valid]/counts[valid]
        item=dict(metric=key,paired_tasks=len(candidate),observed_pairs=int(finite.sum()),
            baseline_mean=float(a[finite].mean()) if finite.any() else None,
            candidate_mean=float(b[finite].mean()) if finite.any() else None,
            mean_candidate_minus_baseline=float(difference[finite].mean()) if finite.any() else None,
            paired_difference_percentile_95_CI=list(map(float,np.quantile(means,[.025,.975]))) if len(means) else None,
            conditional_on_both_completing=bool(times and not finite.all()))
        if times:item.update(baseline_observed=int(af.sum()),candidate_observed=int(bf.sum()),baseline_censored=int((~af).sum()),candidate_censored=int((~bf).sum()))
        metrics.append(item)
    for r in candidate:
        a=base[r['case_id']];item=dict(case_id=r['case_id'],scenario_class=int(float(r['scenario_class'])))
        for key in plan['metrics']:
            item['baseline_'+key]=float(a[key]);item['candidate_'+key]=float(r[key]);item['difference_'+key]=float(r[key])-float(a[key])
        paired.append(item)
    with (ROOT/f'reports/{stage}_paired_metrics.csv').open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(paired[0]));w.writeheader();w.writerows(paired)
    result=dict(status='DESCRIPTIVE_PAIRED_TASK_BOOTSTRAP',stage=stage,plan=plan,primary_heavy_peak_reduction=primary,metrics=metrics,
        scope='Task-level finite synthetic-model cohort. Confidence intervals describe task resampling; no identification, physical-machine population, safety probability, or threshold redefinition. Stress not pooled with primary validation.')
    energy=list(csv.DictReader((ROOT/f'reports/{stage}_energy.csv').open(encoding='utf-8-sig')))
    energy_metrics=[]
    for key in ['signed_AC_J','positive_AC_J','AC_return_J','losses_J','stored_change_J','load_work_J','left_sample_energy_residual_J']:
        a=np.array([float(r[key]) for r in energy if r['variant']=='window_cost'])
        b=np.array([float(r[key]) for r in energy if r['variant']==variant])
        assert len(a)==len(b)==len(candidate)
        energy_metrics.append(dict(metric=key,baseline_mean_J=float(a.mean()),candidate_mean_J=float(b.mean()),mean_difference_J=float(b.mean()-a.mean())))
    result['modeled_energy_descriptive_only']=energy_metrics
    (ROOT/f'reports/{stage}_descriptive_statistics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(stage=stage,primary=primary,metrics=metrics),ensure_ascii=True,indent=2))
if __name__=='__main__':run(sys.argv[1])
