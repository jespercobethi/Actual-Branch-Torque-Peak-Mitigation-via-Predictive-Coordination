from pathlib import Path
import csv, json, math

base = Path(__file__).resolve().parent.parent
read = lambda p: list(csv.DictReader(p.open(encoding='utf-8-sig', newline='')))
prior = read(base.parent/'week4_20261026_v1/results/all_metrics.csv')
key = lambda row: (row['stage'], row['case_id'], row['variant'])
prior = {key(row): row for row in prior}
rows = [dict(row, stage='observed_baselines') for p in (base/'tests/isolated_preferences_probe_20261106/results/observed_baselines').glob('*_metrics.csv') for row in read(p)]
assert len(rows) == len({key(row) for row in rows}) == 8
timing = {'source_csv','wall_seconds','solver_p95_ms','instrumented_full_control_p50_ms','instrumented_full_control_p95_ms','instrumented_full_control_max_ms'}
corrected = {'output_limit_Nm','nominal_prediction_excess_peak_Nm','actual_output_excess_peak_Nm','actual_output_excess_branch_time_s','actual_output_excess_any_branch_time_s','actual_output_excess_integral_Nms','final_tight_hard_infeasible_steps'}
def equal(a, b):
    try:
        a, b = float(a), float(b)
        return a == b or (math.isnan(a) and math.isnan(b))
    except ValueError:
        return a == b
bad, count = [], 0
for row in rows:
    old = prior[key(row)]
    for field in old.keys()-timing-corrected:
        count += 1
        if not equal(old[field], row[field]):
            bad.append(dict(task=key(row), field=field, old=old[field], new=row[field]))
result = dict(scope='Eight baseline probe metric rows only; not full signal or G0 acceptance', trajectories=8,
              non_timing_non_diagnostic_field_checks=count, mismatches=bad, passed=not bad, full_G0_pass=False)
(base/'evidence/isolated_probe_metric_pilot.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
assert not bad
