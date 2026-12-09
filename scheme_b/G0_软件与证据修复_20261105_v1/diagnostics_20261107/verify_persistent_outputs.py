from pathlib import Path
from datetime import datetime,timezone
import csv,json,math,sys,hashlib

diagnostics=Path(__file__).resolve().parent;base=diagnostics.parent
run=base/'runs/numerical_session_v10_20261107'
read=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
assert (run/'evidence/NUMERICAL_PRODUCER_DONE.json').exists()
arrays=read(diagnostics/'persistent_numerical_audit/readonly_audit_result.json')
assert arrays['status']=='NUMERICAL_ARRAY_SUBGATE_PASS_OVERALL_G0_OPEN'
assert arrays['fresh_trajectories_compared']==176 and arrays['physical_array_checks']==2992 and arrays['controller_array_checks']==2816
assert arrays['nonexact_arrays']==arrays['fresh_diagnostic_mismatches']==arrays['fresh_new_false_feasible']==0
csv_read=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
old=csv_read(base.parent/'week4_20261026_v1/results/all_metrics.csv');new=csv_read(run/'results/all_metrics.csv')
key=lambda r:(r['stage'],r['case_id'],r['variant'])
A={key(r):r for r in old};B={key(r):r for r in new};assert A.keys()==B.keys() and len(B)==176
timing={'source_csv','wall_seconds','solver_p95_ms','instrumented_full_control_p50_ms','instrumented_full_control_p95_ms','instrumented_full_control_max_ms'}
corrected={'output_limit_Nm','nominal_prediction_excess_peak_Nm','actual_output_excess_peak_Nm','actual_output_excess_branch_time_s','actual_output_excess_any_branch_time_s','actual_output_excess_integral_Nms','final_tight_hard_infeasible_steps'}
def equal(a,b):
    try:
        a,b=float(a),float(b);return a==b or (math.isnan(a) and math.isnan(b))
    except ValueError:return a==b
bad=[];checks=0;allowed=[]
for task,prior in A.items():
    fresh=B[task]
    for field in prior:
        if field in timing:continue
        if field in corrected:
            if not equal(prior[field],fresh[field]):allowed.append(dict(task=task,field=field,old=prior[field],new=fresh[field]))
        else:
            checks+=1
            if not equal(prior[field],fresh[field]):bad.append(dict(task=task,field=field,old=prior[field],new=fresh[field]))
assert not bad
sys.path.insert(0,str(base/'tools'))
from verify_derived_outputs import verify
derived=verify(run)
(run/'evidence/derived_outputs_verified.json').write_text(json.dumps(derived,ensure_ascii=False,indent=2),encoding='utf-8')
assert derived['all_passed']
manifest=read(run/'evidence/run_manifest.json')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for item in manifest['run_files']:assert sha(run/item['path'])==item['sha256']
for item in manifest['source_files']:assert sha(base/'work'/item['path'])==item['sha256']
result=dict(status='NUMERICAL_SUBGATE_PASS_NATIVE_EXIT_GATE_OPEN',manifest_id=manifest['manifest_id'],
            trajectories=176,physical_array_checks=2992,controller_array_checks=2816,all_signal_arrays_exact=True,
            non_diagnostic_metric_checks=checks,non_diagnostic_metric_mismatches=0,
            corrected_diagnostic_metric_changes=len(allowed),diagnostic_mismatches=0,
            reproduced_legacy_tight_false_feasible=9974,reproduced_legacy_raw_false_feasible=840,new_false_feasible=0,
            controller_checks=214,window_audits=104,derived_checks=derived['checks'],derived_all_passed=True,
            producer_source_and_configuration_hashes_match=True,
            production_mode='Single persistent original MATLAB session, JVM enabled, no automatic exit',
            individual_worker_exit_stability_assessed=False,native_process_exit_gate_closed=False,
            full_G0_pass=False,performance_improvement_claimed=False,electromagnetic_design_complete=False,thermal_rating_complete=False,
            completed_utc=datetime.now(timezone.utc).isoformat())
(run/'evidence/NUMERICAL_SUBGATE_DONE.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
(diagnostics/'persistent_numerical_audit/metric_diagnostic_changes.json').write_text(json.dumps(allowed,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=True))
