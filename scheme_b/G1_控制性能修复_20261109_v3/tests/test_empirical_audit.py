"""Known-answer checks: one branch/node miss, domain exit, missing feature, duplicate."""
from pathlib import Path
import tempfile,sys,csv,json,hashlib,contextlib,io
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import apply_calibration_audit as audit
def write_json(root,rel,value):
    p=root/rel;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value),encoding='utf-8')
def write_csv(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with tempfile.TemporaryDirectory(prefix='g1_empirical_known_answer_') as folder:
    root=Path(folder);audit.ROOT=root;(root/'reports').mkdir();data=root/'results/calibration_windows';data.mkdir(parents=True)
    nodes=[.001,.005,.01,.02,.03];methods=['window_cost','blade_handoff']
    write_json(root,'config/frozen_algorithm.json',dict(nodes_s=nodes,selected_variant=methods[1]))
    write_json(root,'evidence/algorithm.json',dict(files=[]))
    digest=hashlib.sha256((root/'evidence/algorithm.json').read_bytes()).hexdigest()
    bounds={m:{'1':{'feature':dict(expanded_min=-1,expanded_max=1)}} for m in methods}
    cal=dict(algorithm_manifest='evidence/algorithm.json',algorithm_manifest_sha256=digest,
        margins_Nm={m:{'1':{str(h):2. for h in nodes}} for m in methods},observed_feature_domains=bounds)
    write_json(root,'config/frozen_empirical_calibration.json',cal)
    write_json(root,'evidence/calibration_frozen.json',dict(calibration_json_sha256=hashlib.sha256((root/'config/frozen_empirical_calibration.json').read_bytes()).hexdigest()))
    errors=[];features=[]
    for i in range(1,25):
        for method in methods:
            features.append(dict(case_id=f'K{i:03}',variant=method,start_s=.25,context=1,
                feature='nan' if method==methods[1] and i==23 else 2. if method==methods[1] and i==24 else 0.))
            for h in nodes:
                e3=2.5 if method==methods[1] and i==24 and h==.03 else .2
                errors.append(dict(case_id=f'K{i:03}',variant=method,start_s=.25,context=1,node_s=h,
                    error_1_Nm=1.,error_2_Nm=-.5,error_3_Nm=e3,max_abs_error_Nm=max(1.,e3)))
    path=data/'known_errors.csv';write_csv(path,errors);write_csv(data/'known_features.csv',features)
    with contextlib.redirect_stdout(io.StringIO()):audit.run('calibration')
    report=json.loads((root/'reports/calibration_empirical_audit.json').read_text())
    b,c=report['policy_summaries']
    assert b['missed_node_rows']==0 and b['all_nodes_covered_trajectories']==24
    assert c['missed_node_rows']==1 and c['all_nodes_covered_trajectories']==23
    assert c['all_nodes_covered_windows']==23 and c['not_confirmed_full_domain_windows']==2
    assert c['confirmed_out_of_domain_windows']==1 and c['unavailable_feature_windows']==1
    assert sum(g['covered_branch_rows'] for g in report['group_summaries'])==48*5*3-1
    write_csv(path,errors+[errors[0]])
    try:
        with contextlib.redirect_stdout(io.StringIO()):audit.run('calibration')
        raise RuntimeError('Duplicate node incorrectly accepted')
    except AssertionError:pass
    errors[0]['max_abs_error_Nm']=0.;write_csv(path,errors)
    try:
        with contextlib.redirect_stdout(io.StringIO()):audit.run('calibration')
        raise RuntimeError('Corrupted max residual incorrectly accepted')
    except AssertionError:pass
print('PASS: one branch/node miss retained; domain exit and unavailable feature distinct; duplicate/corrupt residual refused')
