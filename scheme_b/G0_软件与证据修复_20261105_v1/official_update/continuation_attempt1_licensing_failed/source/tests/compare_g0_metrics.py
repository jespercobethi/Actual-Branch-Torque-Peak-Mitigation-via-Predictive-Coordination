from pathlib import Path
import csv,json,math,sys
base=Path(__file__).resolve().parent.parent
old=base.parent/'week4_20261026_v1/results/all_metrics.csv'
fresh=(Path(sys.argv[1]) if len(sys.argv)>1 else base/'runs/full_regression_v4')/'results/all_metrics.csv'
read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
a=read(old);b=read(fresh)
key=lambda r:(r['stage'],r['case_id'],r['variant'])
A={key(x):x for x in a};B={key(x):x for x in b};assert A.keys()==B.keys() and len(A)==176
timing={'source_csv','wall_seconds','solver_p95_ms','instrumented_full_control_p50_ms','instrumented_full_control_p95_ms','instrumented_full_control_max_ms'}
corrected={'output_limit_Nm','nominal_prediction_excess_peak_Nm','actual_output_excess_peak_Nm','actual_output_excess_branch_time_s','actual_output_excess_any_branch_time_s','actual_output_excess_integral_Nms','final_tight_hard_infeasible_steps'}
new={'vector_intervened_updates','vector_intervention_unknown_updates','total_intervened_updates','nominal_output_violating_updates','tightened_output_violating_updates','output_enforced_updates'}
def eq(x,y):
    try:
        x=float(x);y=float(y)
        return x==y or math.isnan(x) and math.isnan(y)
    except (ValueError,TypeError):return x==y
comparison=[];changes=[];bad=[]
for k,x in B.items():
    assert set(x)-set(A[k])==new,(k,set(x)-set(A[k]))
    for field,prior in A[k].items():
        if field in timing:continue
        same=eq(prior,x[field])
        row=dict(stage=k[0],case_id=k[1],variant=k[2],field=field,original=prior,repaired=x[field],exact_equal=same,allowed_diagnostic_change=field in corrected)
        comparison.append(row)
        if not same:
            changes.append(row)
            if field not in corrected:bad.append(row)
def save(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
save(base/'evidence/metric_regression.csv',comparison)
if changes:save(base/'evidence/diagnostic_metric_changes.csv',changes)
report=dict(trajectories=176,non_timing_original_field_checks=len(comparison),non_diagnostic_mismatches=len(bad),allowed_diagnostic_differences=len(changes),allowed_fields=sorted(corrected),new_fields=sorted(new),details=bad)
(base/'evidence/metric_regression.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='details'},ensure_ascii=False))
assert not bad,bad[:3]
