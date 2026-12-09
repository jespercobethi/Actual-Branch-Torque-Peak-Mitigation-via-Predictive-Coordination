from pathlib import Path
import csv,json,math,statistics
root=Path(__file__).resolve().parent
p=json.loads((root/'config/protocol.json').read_text('utf-8-sig'))
counts=json.loads((root/'config/job_counts.json').read_text('utf-8'))
def read(p):
    rows=list(csv.DictReader(p.open(encoding='utf-8-sig')))
    for r in rows:
        for k,v in list(r.items()):
            try:r[k]=float(v)
            except ValueError:pass
    return rows
def write(name,rows):
    with (root/'results'/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def mean(rows,key):
    v=[r[key] for r in rows if isinstance(r.get(key),(float,int)) and math.isfinite(r[key])]
    return statistics.mean(v) if v else None
allrows=[];regressions=[];failures=[]
for stage,n in counts.items():
    if stage=='total':continue
    rows=[]
    for file in sorted((root/'results'/stage).glob('*__*_metrics.csv')):
        r=read(file);assert len(r)==1;r[0]['stage']=stage;r[0]['source_csv']=str(file);rows+=r
    assert len(rows)==n,(stage,len(rows),n)
    assert len({(r['case_id'],r['variant']) for r in rows})==n
    allrows+=rows
    failures += [str(f) for f in (root/'results'/stage).glob('*_FAILED.json')]
    for f in (root/'results'/stage).glob('*_DONE.json'):
        d=json.loads(f.read_text('utf-8'));reg=d['regression']
        if reg['applicable']:regressions.append(dict(label=d['label'],**reg))
assert len(allrows)==176
write('all_metrics.csv',allrows)
groups=[]
for split,variant in sorted({(r['split'],r['variant']) for r in allrows}):
    rs=[r for r in allrows if (r['split'],r['variant'])==(split,variant)]
    g=dict(split=split,variant=variant,n=len(rs))
    for key in ('tau_peak_Nm','angle_rmse_deg','angle_peak_deg','capacity_share_rms_Nm','energy_input_J','load_work_J',
                'reverse_duration_s','minimum_blade_speed_deg_s','executed_total_change_impulse_Nms','proposed_total_change_impulse_Nms',
                'instrumented_full_control_p95_ms','common_excess_integral_Nms'):
        g['mean_'+key]=mean(rs,key)
    for key in ('admitted_updates','task_block_updates','monitor_block_updates','numeric_failure_steps','candidate_numeric_failures',
                'legacy_software_failure','tail_settled_observed','applied_margin_uncovered_updates','applied_margin_trajectory_covered'):
        g['sum_'+key]=sum(r[key] for r in rs)
    g['actual_exceeding_trajectories']=sum(r['common_excess_peak_Nm']>1 for r in rs)
    groups.append(g)
write('summary_by_split_method.csv',groups)
val=[r for r in allrows if r['split']=='validation'];base={r['case_id']:r for r in val if r['variant']=='window_cost'}
pairs=[];decisions=[]
for variant in p['validation_variants']:
    if variant=='window_cost':continue
    rs=[r for r in val if r['variant']==variant]
    for r in rs:
        b=base[r['case_id']]
        pairs.append(dict(case_id=r['case_id'],variant=variant,scenario_class=r['scenario_class'],
            peak_change_percent=100*(r['tau_peak_Nm']/b['tau_peak_Nm']-1),
            raw_rmse_change_percent=100*(r['angle_rmse_deg']/b['angle_rmse_deg']-1),
            admitted_updates=r['admitted_updates'],legacy_failure=r['legacy_software_failure']))
    heavy=[r for r in rs if r['scenario_class']==3];bb=[base[r['case_id']] for r in heavy]
    reduction=100*(1-mean(heavy,'tau_peak_Nm')/mean(bb,'tau_peak_Nm'))
    no_peak_harm=all(r['tau_peak_Nm']<=base[r['case_id']]['tau_peak_Nm']*1.01+1e-8 for r in rs)
    no_rmse_harm=all(r['angle_rmse_deg']<=base[r['case_id']]['angle_rmse_deg']*1.05+1e-10 for r in rs)
    no_new_failure=all(r['legacy_software_failure']<=base[r['case_id']]['legacy_software_failure'] for r in rs)
    no_new_censor=all(r['tail_settled_observed']>=base[r['case_id']]['tail_settled_observed'] for r in rs)
    numeric=sum(r['numeric_failure_steps']+r['candidate_numeric_failures'] for r in rs)==0
    decisions.append(dict(variant=variant,heavy_n=4,heavy_mean_peak_reduction_percent=reduction,
        reduction_at_least_5_percent=reduction>=5,no_peak_harm_over_1percent=no_peak_harm,no_raw_rmse_harm_over_5percent=no_rmse_harm,
        no_new_legacy_failure=no_new_failure,no_new_completion_censoring=no_new_censor,numerical_checks_pass=numeric,
        admitted_updates=sum(r['admitted_updates'] for r in rs),pass_pilot_gate=reduction>=5 and no_peak_harm and no_rmse_harm and no_new_failure and no_new_censor and numeric))
write('paired_validation_vs_window.csv',pairs);write('predeclared_decision_gate.csv',decisions)
# Held-command validation: compare same new calibration global and contextual envelopes for every policy.
cal=json.loads((root/'config/context_calibration.json').read_text('utf-8'));window_stats=[];coverage=[]
for file in sorted((root/'results/validation_windows').glob('*__*_errors.csv')):
    rr=read(file);label=file.name.removesuffix('_errors.csv');parts=label.split('__');variant=parts[1];case_id=parts[0].split('_')[-1]
    missedg=missedc=misseda=0
    for r in rr:
        j=min(range(5),key=lambda j:abs(cal['nodes_s'][j]-r['node_s']));c=int(r['context'])-1
        missedg+=r['max_abs_error_Nm']>cal['global_margin_Nm'][j]+.02
        missedc+=r['max_abs_error_Nm']>cal['margin_Nm'][c][j]+.02
        misseda+=r['applied_margin_covered']==0
    coverage.append(dict(case_id=case_id,variant=variant,node_window_rows=len(rr),global_uncovered=missedg,context_uncovered=missedc,applied_uncovered=misseda))
assert len(coverage)==96
write('window_coverage_per_trajectory.csv',coverage)
for variant in p['validation_variants']:
    rr=[r for r in coverage if r['variant']==variant]
    window_stats.append(dict(variant=variant,trajectories=len(rr),node_window_rows=sum(r['node_window_rows'] for r in rr),
        global_uncovered=sum(r['global_uncovered'] for r in rr),context_uncovered=sum(r['context_uncovered'] for r in rr),
        global_covered_trajectories=sum(r['global_uncovered']==0 for r in rr),context_covered_trajectories=sum(r['context_uncovered']==0 for r in rr)))
write('window_coverage_summary.csv',window_stats)
summary=dict(status='COMPLETED',new_trajectories=len(allrows),task_failures=failures,groups=groups,pilot_decisions=decisions,window_coverage=window_stats,
    controller_checks=json.loads((root/'results/controller_checks.json').read_text('utf-8')),
    trajectory_checks=json.loads((root/'results/validation_trajectory_checks.json').read_text('utf-8')),
    momentum_identity=json.loads((root/'results/events/audit.json').read_text('utf-8')),
    regressions=regressions,calibration=cal,total_numeric_failures=sum(r['numeric_failure_steps'] for r in allrows),
    total_candidate_numeric_failures=sum(r['candidate_numeric_failures'] for r in allrows))
(root/'results/week4_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
for d in decisions:print(d)
print('SUMMARY_COMPLETE',len(allrows),'trajectories;',len(coverage),'window audits')
