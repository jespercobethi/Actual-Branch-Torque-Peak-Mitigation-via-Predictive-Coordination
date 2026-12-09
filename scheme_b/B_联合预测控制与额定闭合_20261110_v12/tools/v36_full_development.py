from v36_case_runner import *
frozen();choice=read(P36/'refinement_decision.json')['selected'];assert choice is not None
assert not (P36/'full_development_decision.json').exists()
build=choice['build'];jobs=jobs_all()
cached=[r for r in csv_rows(P36/'refinement_metrics.csv') if r['variant']==build['name']]
assert len(cached)==21
rows=cached[:];keys={(r['group'],r['case_id']) for r in cached};processes=[]
write(E36/'full_development_start.json',dict(utc=utc(),before_additional_outputs=True,policy=build,
      groups=['old_stress16','old_validation80','observed_round1_stress16','observed_round1_primary80'],
      cached_tasks=21,new_executions=171,new_independent_units=0,source_freeze_sha256=sha(E36/'source_freeze.json')))
for job in jobs:
 if (job['group'],job['case']) in keys:continue
 row,receipt=run_case(build,job,'full_development');rows.append(row);processes.append(receipt)
 if len(processes)%12==0 or len(rows)==192:
  save_rows(P36/'full_development_metrics_partial.csv',rows);write(E36/'full_development_processes_partial.json',processes)
  progress('FULL_DEVELOPMENT',completed=len(rows),planned=192,last_group=job['group'],last_case=job['case'])
assert len(rows)==192
groups=decisions_for(rows,jobs,build['name']);joint=all(q['development_or_validation_performance_pass'] for q in groups.values())
save_rows(P36/'full_development_metrics.csv',rows);frozen()
write(P36/'full_development_decision.json',dict(utc=utc(),status='ALL192_OBSERVED_DEVELOPMENT_COMPLETE',
      policy=build['name'],build=build,all_groups_pass=joint,groups=groups,
      minimum_normalized_slack=minimum_slack(groups),new_independent_units=0,processes=processes,
      original_gates_not_relaxed=True,screen_dense_outputs_removed=True,controller_adopted=False))
progress('FULL_DEVELOPMENT_COMPLETE',joint_pass=joint,
         groups={k:dict(gain_pct=q['heavy_mean_peak_reduction_percent'],reverse=q['worst']['reverse_speed_worsening_deg_s'],passed=q['development_or_validation_performance_pass']) for k,q in groups.items()})
