"""Aggregate only atomic task rows; retain failed tasks and old-version results."""
from pathlib import Path
import csv, json, math, statistics, hashlib

root=Path(__file__).resolve().parent
v1=root.parent/'week3_20261026_v1'

def load_rows(folder):
    rows=[]
    for p in sorted(folder.glob('*__*_metrics.csv')):
        items=list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
        assert len(items)==1,p
        r=items[0]
        for k,v in list(r.items()):
            try:r[k]=float(v)
            except ValueError:pass
        r['source_csv']=str(p)
        rows.append(r)
    assert len({(r['split'],r['case_id'],r['variant']) for r in rows})==len(rows)
    return rows

def dump_csv(p,rows):
    if not rows:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def average(rows,key):
    vals=[r[key] for r in rows if isinstance(r.get(key),(int,float)) and math.isfinite(r[key])]
    return statistics.mean(vals) if vals else None

def summarize(rows):
    groups=[]
    for split,variant in sorted({(r['split'],r['variant']) for r in rows}):
        group=[r for r in rows if (r['split'],r['variant'])==(split,variant)]
        q=dict(split=split,variant=variant,n=len(group))
        for k in ('tau_peak_Nm','angle_rmse_deg','tail_rmse_deg','capacity_share_rms_Nm',
                  'energy_input_J','load_work_J','common_excess_peak_Nm','common_excess_integral_Nms',
                  'max_uniform_slack_Nm','slack_integral_Nms','max_raw_governed_deflection_deg',
                  'instrumented_full_control_p50_ms','instrumented_full_control_p95_ms'):
            q['mean_'+k]=average(group,k)
        for k in ('numeric_failure_steps','output_infeasible_steps','recovery_steps','total_governance_steps',
                  'final_tight_hard_infeasible_steps','legacy_software_failure',
                  'executed_1ms_uncovered_updates','executed_1ms_uncovered_branch_points',
                  'executed_trajectory_covered','tail_settled_observed'):
            q['sum_'+k]=sum(r[k] for r in group if math.isfinite(r[k]))
        q['max_constraint_residual_Nm']=max(r['constraint_residual_Nm'] for r in group)
        q['max_relaxed_constraint_residual_Nm']=max(r['max_relaxed_constraint_residual_Nm'] for r in group)
        q['max_observed_tau_Nm']=max(r['tau_peak_Nm'] for r in group)
        q['actual_exceeding_trajectories']=sum(r['common_excess_peak_Nm']>1 for r in group)
        q['mean_observed_tail_entry_s']=average([r for r in group if r['tail_settled_observed']], 'tail_settled_entry_s')
        groups.append(q)
    return groups

def paired(rows,split):
    group=[r for r in rows if r['split']==split]
    base={r['case_id']:r for r in group if r['variant']=='window_cost'}
    pairs=[]
    for r in group:
        if r['variant']=='window_cost':continue
        b=base[r['case_id']]
        p=dict(case_id=r['case_id'],variant=r['variant'],scenario_class=r['scenario_class'])
        for key in ('tau_peak_Nm','angle_rmse_deg','capacity_share_rms_Nm','energy_input_J','load_work_J',
                    'common_excess_integral_Nms','tail_rmse_deg'):
            p['difference_'+key]=r[key]-b[key]
        p['peak_reduction_percent']=100*(b['tau_peak_Nm']-r['tau_peak_Nm'])/b['tau_peak_Nm']
        p['raw_rmse_change_percent']=100*(r['angle_rmse_deg']-b['angle_rmse_deg'])/b['angle_rmse_deg']
        p['tail_settled_observed']=r['tail_settled_observed']
        p['baseline_tail_settled_observed']=b['tail_settled_observed']
        pairs.append(p)
    return pairs

def verify_sources(base):
    obj=json.loads((base/'evidence/prevalidation_source_manifest.json').read_text('utf-8'))
    changed=[]
    for item in obj['files']:
        p=base/item['path']
        if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:
            changed.append(item['path'])
    return dict(files=len(obj['files']),changed=changed,frozen_utc=obj['frozen_utc'])

a=load_rows(v1/'results/main');cal=load_rows(v1/'results/calibration');b=load_rows(root/'results/main')+load_rows(root/'results/sensitivity_repair')
failures=[str(p) for folder in (v1/'results/main',v1/'results/calibration',root/'results/main',root/'results/sensitivity_repair') for p in folder.glob('*_FAILED.json')]
assert len(a)==90 and len(cal)==8 and len(b)==84,(len(a),len(cal),len(b),failures)
dump_csv(v1/'results/all_main_metrics.csv',a);dump_csv(root/'results/all_main_metrics.csv',b)
dump_csv(v1/'results/all_calibration_metrics.csv',cal)
# Reuse unmodified non-governed v1 trajectories only for the observed-state repair comparison.
observed=[r.copy() for r in a if not str(r['variant']).startswith('govern') and r['variant']!='recover60']
for r in observed:
    if r['split']=='validation':r['split']='observed_validation_replay'
observed += [r for r in b if r['split']!='validation_fresh']
assert len({(r['split'],r['case_id'],r['variant']) for r in observed})==90
dump_csv(root/'results/observed_comparison_with_reused_baselines.csv',observed)
groups1=summarize(a);groups2=summarize(observed+[r for r in b if r['split']=='validation_fresh'])
dump_csv(v1/'results/summary_by_split_method.csv',groups1);dump_csv(root/'results/summary_by_split_method.csv',groups2)
pairs=paired(b,'validation_fresh');dump_csv(root/'results/paired_fresh_vs_window.csv',pairs)
dump_csv(root/'results/paired_observed_V_vs_window.csv',paired(observed,'observed_validation_replay'))
reg=[];terminal=[]
for base in (v1,root):
    for p in (base/'results/main').glob('*_DONE.json'):
        d=json.loads(p.read_text('utf-8'))
        if d['regression']['applicable']:reg.append(d['regression'])
        if 'terminal_frozen' in d['label']:terminal.append(d['terminal_prediction_log_error_Nm'])
old=json.loads((v1/'evidence/week2_before_manifest.json').read_text('utf-8'))
changed=[]
for item in old:
    p=Path(item['path'])
    if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:changed.append(str(p))
audit=dict(week2_files=len(old),week2_changed=changed,v1=verify_sources(v1),v2=verify_sources(root),
           calibration_margin_sha_identical=(v1/'config/calibrated_margin.json').read_bytes()==(root/'config/calibrated_margin.json').read_bytes())
(root/'evidence/final_source_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
assert not changed and not audit['v1']['changed'] and not audit['v2']['changed'] and audit['calibration_margin_sha_identical']
summary=dict(status='COMPLETED_WITH_NEGATIVE_RESULTS_RETAINED',v1_trajectories=98,v2_new_trajectories=84,total_new_trajectories=182,
    task_failures=failures,v1_numeric_fallbacks=sum(r['numeric_failure_steps'] for r in a),
    v2_numeric_fallbacks=sum(r['numeric_failure_steps'] for r in b),
    solver_checks=json.loads((root/'results/solver_checks.json').read_text('utf-8')),
    repaired_failure_snapshots=json.loads((root/'results/repaired_failure_snapshots.json').read_text('utf-8')),
    baseline_regressions=len(reg),all_baseline_regressions_passed=all(r['passed'] for r in reg),
    regression_max_state_difference=max(r['max_state_difference'] for r in reg),
    regression_max_tau_difference_Nm=max(r['max_tau_difference_Nm'] for r in reg),
    terminal_diagnostic_trajectories=len(terminal),max_terminal_diagnostic_error_Nm=max(terminal),
    calibration=json.loads((v1/'results/calibration_margin/report.json').read_text('utf-8')),
    old_validation_margin=json.loads((v1/'results/validation_margin/report.json').read_text('utf-8')),
    fresh_validation_margin=json.loads((root/'results/validation_fresh_margin/report.json').read_text('utf-8')),
    source_audit=audit,groups=groups2)
(root/'results/week3_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
for g in groups2:
    if g['split']=='validation_fresh':
        print(g['variant'], 'n=',g['n'],'peak=',round(g['mean_tau_peak_Nm'],3),'raw=',round(g['mean_angle_rmse_deg'],6),
              'fallbacks=',g['sum_numeric_failure_steps'],'slack=',round(g['mean_max_uniform_slack_Nm'],3),'covered=',g['sum_executed_trajectory_covered'])
print('TOTAL',summary['total_new_trajectories'],'v1 numerical fallbacks',summary['v1_numeric_fallbacks'],'v2',summary['v2_numeric_fallbacks'])
