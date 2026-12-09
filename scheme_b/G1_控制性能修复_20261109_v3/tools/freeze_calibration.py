from pathlib import Path
import json,csv,hashlib,math,datetime
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read_csv(p):return list(csv.DictReader(p.open(encoding='utf-8-sig')))
assert not (ROOT/'evidence/calibration_frozen.json').exists(),'Refuse to replace calibration freeze'
assert not (ROOT/'results/validation').exists(),'Validation must remain unseen'
rows=[];features=[]
for p in sorted((ROOT/'results/calibration_windows').glob('*_errors.csv')):rows.extend(read_csv(p))
for p in sorted((ROOT/'results/calibration_windows').glob('*_features.csv')):features.extend(read_csv(p))
assert len({(r['case_id'],r['variant']) for r in rows})==48
assert len({(r['case_id'],r['variant']) for r in features})==48
algorithm=json.loads((ROOT/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
active_manifest=json.loads((ROOT/'config/calibration_stage.json').read_text(encoding='utf-8'))['algorithm_manifest']
nodes=algorithm['nodes_s'];methods=['window_cost',algorithm['selected_variant']];margins={};domains={}
columns=['raw_error_deg','blade_speed_deg_s','received_capacity_min_A','received_capacity_max_A','slow_support_utilization','consistency_residual_Nm','measured_dq_peak_A','estimated_branch_torque_peak_Nm','fast_support_utilization']
for method in methods:
    margins[method]={};domains[method]={}
    global_max={str(h):max(float(r['max_abs_error_Nm']) for r in rows if r['variant']==method and abs(float(r['node_s'])-h)<1e-12) for h in nodes}
    for context in [1,2]:
        margins[method][str(context)]={}
        for h in nodes:
            rr=[float(r['max_abs_error_Nm']) for r in rows if r['variant']==method and int(r['context'])==context and abs(float(r['node_s'])-h)<1e-12]
            margins[method][str(context)][str(h)]=1.1*(max(rr) if rr else global_max[str(h)])
        ff=[r for r in features if r['variant']==method and int(r['context'])==context];domains[method][str(context)]={}
        for column in columns:
            values=[float(r[column]) for r in ff if r[column] and math.isfinite(float(r[column]))]
            if values:
                lo,hi=min(values),max(values);padding=.1*(hi-lo)
                domains[method][str(context)][column]=dict(min=lo,max=hi,expanded_min=lo-padding-1e-12,expanded_max=hi+padding+1e-12,observed_finite_values=len(values))
            else:domains[method][str(context)][column]=None
original=read_csv(ROOT/'results/calibration/summary.csv');refined=read_csv(ROOT/'results/numerical_refinement/summary.csv')
lookup={(r['case_id'],r['variant']):r for r in original};max_integral=0.;max_time=0.;refinement=[]
for r in refined:
    if int(r['numerical_substeps'])!=4:continue
    b=lookup[(r['case_id'],r['variant'])]
    integral=abs(float(r['common_excess_integral_Nms'])-float(b['common_excess_integral_Nms']))
    duration=abs(float(r['common_excess_any_branch_s'])-float(b['common_excess_any_branch_s']))
    max_integral=max(max_integral,integral);max_time=max(max_time,duration)
    refinement.append(dict(case_id=r['case_id'],variant=r['variant'],original_substeps=1,reference_substeps=4,excess_integral_difference_Nms=integral,excess_duration_difference_s=duration))
assert len(refinement)==4
tolerances=dict(excess_integral_Nms=max(1e-6,2*max_integral),excess_duration_s=max(1e-4,2*max_time),rule='Before validation: twice the maximum original-vs-4-substep difference on fresh K003/K007 and both policies; floors 1e-6 Nms and one original 100us sample. Original peak/RMSE/relative gates unchanged.',cases=refinement)
(ROOT/'config/frozen_numerical_tolerances.json').write_text(json.dumps(tolerances,ensure_ascii=False,indent=2),encoding='utf-8')
report=dict(status='CALIBRATION_ONLY_EMPIRICAL_ENVELOPES_FROZEN',tasks=24,trajectories=48,held_input_node_rows=len(rows),feature_windows=len(features),policy_separate=True,margin_rule='1.10 times calibration-only maximum absolute residual, by policy/context/node across all three branches; empty context falls back to that policy global node maximum',margins_Nm=margins,observed_feature_domains=domains,domain_rule='Calibration min/max expanded by10% of observed span; unknown/nonfinite feature availability reported separately',scope='Held command, scheduled true exogenous replay OFFLINE ONLY. No deterministic or probabilistic safety bound; no baseline-to-candidate coverage transfer; calibration does not tune controller gains.',algorithm_manifest=active_manifest,algorithm_manifest_sha256=sha(ROOT/active_manifest))
(ROOT/'config/frozen_empirical_calibration.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
paths=[]
for directory in ['results/calibration','results/calibration_windows','results/numerical_refinement']:
    paths.extend(p for p in (ROOT/directory).rglob('*') if p.is_file())
manifest=dict(status='CALIBRATION_AND_NUMERICAL_TOLERANCES_FROZEN_BEFORE_VALIDATION',frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sorted(paths)],calibration_json_sha256=sha(ROOT/'config/frozen_empirical_calibration.json'),tolerances_json_sha256=sha(ROOT/'config/frozen_numerical_tolerances.json'))
(ROOT/'evidence/calibration_frozen.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(status=manifest['status'],node_rows=len(rows),feature_windows=len(features),tolerances=tolerances),ensure_ascii=True,indent=2))
