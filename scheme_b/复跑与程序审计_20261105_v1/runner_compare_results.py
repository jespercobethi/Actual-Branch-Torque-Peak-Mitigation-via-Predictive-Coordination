from pathlib import Path
import csv,json,hashlib,math,statistics,shutil
BASE=Path(__file__).resolve().parent
NEW=BASE/'replay_week4'
OLD=BASE.parent/'week4_20261026_v1'
E=BASE/'evidence'
def read(p):
    return list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')))
def write(path,rows):
    if not rows:return
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def num(v):
    try:return float(v)
    except (ValueError,TypeError):return None
def equal(a,b):
    x,y=num(a),num(b)
    if x is None or y is None:return a==b
    return x==y or math.isnan(x) and math.isnan(y)
ignore={'source_csv','wall_seconds','solver_p95_ms','instrumented_full_control_p50_ms','instrumented_full_control_p95_ms','instrumented_full_control_max_ms'}
old,new=read(OLD/'results/all_metrics.csv'),read(NEW/'results/all_metrics.csv')
key=lambda r:(r['stage'],r['case_id'],r['variant'])
om,nm={key(r):r for r in old},{key(r):r for r in new}
assert om.keys()==nm.keys() and len(nm)==176
comparisons=[];mismatch=[]
for k,row in nm.items():
    a=om[k]
    for field in row:
        if field in ignore:continue
        good=equal(a[field],row[field]);v,w=num(a[field]),num(row[field]);delta=None if v is None or w is None else abs(v-w)
        check=dict(stage=k[0],case_id=k[1],variant=k[2],field=field,exact_equal=good,original=a[field],rerun=row[field],absolute_difference=delta)
        comparisons.append(check)
        if not good:mismatch.append(check)
write(E/'replay_metric_comparison.csv',comparisons)
check=dict(rows=len(nm),field_checks=len(comparisons),exact_matches=sum(x['exact_equal'] for x in comparisons),mismatches=len(mismatch),ignored_timing_or_path_fields=sorted(ignore),details=mismatch)
(E/'replay_metric_comparison.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf-8')
assert not mismatch,mismatch[:5]
def vals(rs,k):return [float(r[k]) for r in rs if math.isfinite(float(r[k]))]
def mean(rs,k):return statistics.mean(vals(rs,k))
metrics=['tau_peak_Nm','angle_rmse_deg','angle_peak_deg','capacity_share_rms_Nm','current_peak_A','true_current_excess_after_grace_A','voltage_peak_V','motor_speed_peak_rpm','saturation_fraction','energy_input_J','load_work_J','reverse_duration_s','minimum_blade_speed_deg_s','common_excess_integral_Nms','common_excess_any_branch_s','total_command_variation_Nm','instrumented_full_control_p95_ms']
perf=[]
for split in ['validation','development']:
    for v in sorted({r['variant'] for r in new if r['split']==split}):
        for scope in ['all','heavy']:
            rs=[r for r in new if r['split']==split and r['variant']==v and (scope=='all' or float(r['scenario_class'])==3)]
            g=dict(split=split,variant=v,scope=scope,n=len(rs))
            for m in metrics:g['mean_'+m]=mean(rs,m)
            g['maximum_tau_peak_Nm']=max(vals(rs,'tau_peak_Nm'));g['maximum_angle_rmse_deg']=max(vals(rs,'angle_rmse_deg'))
            g['minimum_blade_speed_deg_s']=min(vals(rs,'minimum_blade_speed_deg_s'))
            for m in ['legacy_software_failure','tail_settled_observed','admitted_updates','numeric_failure_steps','candidate_numeric_failures']:g['sum_'+m]=sum(vals(rs,m))
            g['above_80k_trajectories']=sum(float(r['tau_peak_Nm'])>80000 for r in rs)
            perf.append(g)
write(BASE/'全面性能复跑汇总.csv',perf)
source=[]
for sub in ['matlab','vendor','dependency']:
    for p in sorted((OLD/sub).rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(OLD);q=NEW/rel
        oldhash=hashlib.sha256(p.read_bytes()).hexdigest();newhash=hashlib.sha256(q.read_bytes()).hexdigest()
        source.append(dict(path=str(rel).replace('\\','/'),original_sha256=oldhash,rerun_sha256=newhash,byte_equal=oldhash==newhash))
write(E/'replay_source_hash_comparison.csv',source)
assert all(x['byte_equal'] for x in source)
(E/'replay_summary.json').write_text(json.dumps(dict(status='COMPLETED',trajectories=176,source_files=len(source),source_exact=all(x['byte_equal'] for x in source),metrics=check,performance=perf,scope='Frozen controls and experiment parameters; paths rebased only. Times are not deterministic or hardware real-time evidence.'),ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(trajectories=176,metric_checks=len(comparisons),metric_mismatches=len(mismatch),source_files=len(source),all_source_equal=True),ensure_ascii=False))
