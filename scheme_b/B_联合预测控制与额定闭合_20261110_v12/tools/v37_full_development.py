from v36_case_runner import *
frozen();risk=read(E36/'risk_builds_and_source_freeze.json')
for q in risk['files']:assert sha(q['path'])==q['sha256']
choice=read(P36/'risk_guard_decision.json')['selected'];assert choice is not None
assert not (P36/'risk_full_development.json').exists()
build=choice['build'];jobs=jobs_all();rows=[r for r in csv_rows(P36/'risk_metrics.csv') if r['variant']==build['name']]
assert len(rows)==39;cached={(r['group'],r['case_id']) for r in rows};receipts=[]
write(E36/'risk_full_development_start.json',dict(utc=utc(),before_remaining_outputs=True,policy=build,
      cached_tasks=39,planned_total=192,new_independent_units=0))
for job in jobs:
 if (job['group'],job['case']) in cached:continue
 row,receipt=run_case(build,job,'risk_full');rows.append(row);receipts.append(receipt)
 if len(receipts)%16==0 or len(rows)==192:
  save_rows(P36/'risk_full_metrics_partial.csv',rows);write(E36/'risk_full_processes_partial.json',receipts)
  progress('RISK_FULL_DEVELOPMENT',completed=len(rows),planned=192)
groups=decisions_for(rows,jobs,build['name']);joint=all(q['development_or_validation_performance_pass'] for q in groups.values())
save_rows(P36/'risk_full_metrics.csv',rows)
write(P36/'risk_full_development.json',dict(utc=utc(),status='ALL192_RISK_GUARD_DEVELOPMENT_COMPLETE',
      all_groups_pass=joint,groups=groups,build=build,new_independent_units=0,processes=receipts,
      minimum_normalized_slack=minimum_slack(groups),original_gates_not_relaxed=True))
progress('RISK_FULL_DEVELOPMENT_COMPLETE',joint_pass=joint,
         groups={k:dict(gain=q['heavy_mean_peak_reduction_percent'],reverse=q['worst']['reverse_speed_worsening_deg_s'],passed=q['development_or_validation_performance_pass']) for k,q in groups.items()})
