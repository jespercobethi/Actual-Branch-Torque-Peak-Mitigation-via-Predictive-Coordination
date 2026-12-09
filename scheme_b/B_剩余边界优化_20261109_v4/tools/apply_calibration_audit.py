"""Apply frozen, policy-specific empirical margins; never refit on holdout data."""
from pathlib import Path
from collections import defaultdict
import csv,json,hashlib,math,sys
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def table(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
def window_key(row):return (row['case_id'],row['variant'],f"{float(row['start_s']):.9f}")
def node_key(value):
    nodes=read('config/frozen_algorithm.json')['nodes_s']
    found=[h for h in nodes if abs(float(value)-h)<1e-12]
    assert len(found)==1,('unknown node',value)
    return str(found[0])
def run(stage):
    assert stage in ['calibration','validation']
    cal=read('config/frozen_empirical_calibration.json')
    freeze=read('evidence/calibration_frozen.json')
    assert sha(ROOT/'config/frozen_empirical_calibration.json')==freeze['calibration_json_sha256']
    assert sha(ROOT/cal['algorithm_manifest'])==cal['algorithm_manifest_sha256']
    for item in read(cal['algorithm_manifest'])['files']:
        assert sha(ROOT/item['path'])==item['sha256'],item['path']
    if stage=='validation':
        for item in read('evidence/acceptance_frozen.json')['files']:
            assert sha(ROOT/item['path'])==item['sha256'],item['path']
    directory=ROOT/'results'/f'{stage}_windows'
    errors=[];features=[]
    for p in sorted(directory.glob('*_errors.csv')):errors.extend(table(p))
    for p in sorted(directory.glob('*_features.csv')):features.extend(table(p))
    expected=24 if stage=='calibration' else 80
    methods=['window_cost',read('config/frozen_algorithm.json')['selected_variant']]
    assert len({(r['case_id'],r['variant']) for r in errors})==2*expected
    assert set(r['variant'] for r in errors)==set(methods)
    domain={};domain_rows=[]
    for row in features:
        key=window_key(row);assert key not in domain
        context=str(int(row['context']));limits=cal['observed_feature_domains'][row['variant']].get(context)
        violations=[];unknown=[]
        if limits is None:unknown.append('unseen_context')
        else:
            for feature,bound in limits.items():
                value=float(row[feature]) if row.get(feature) else float('nan')
                if bound is None or not math.isfinite(value):unknown.append(feature)
                elif not bound['expanded_min']<=value<=bound['expanded_max']:violations.append(feature)
        inside=not violations and not unknown
        domain[key]=dict(inside=inside,violations=violations,unknown=unknown)
        domain_rows.append(dict(case_id=key[0],variant=key[1],start_s=float(key[2]),context=context,
            in_observed_expanded_domain=int(inside),outside_features=';'.join(violations),unknown_features=';'.join(unknown)))
    groups=defaultdict(list);window_nodes=defaultdict(set);all_rows=[];trajectory=defaultdict(list);window_rows=defaultdict(list)
    seen=set()
    for row in errors:
        key=window_key(row);assert key in domain
        method=row['variant'];context=str(int(row['context']));node=node_key(row['node_s'])
        identity=(*key,node);assert identity not in seen;seen.add(identity);window_nodes[key].add(node)
        residuals=[float(row[f'error_{i}_Nm']) for i in [1,2,3]]
        assert all(math.isfinite(x) for x in residuals)
        error=max(abs(x) for x in residuals)
        assert abs(error-float(row['max_abs_error_Nm']))<1e-7
        margin=cal['margins_Nm'][method][context][node]
        assert math.isfinite(margin) and margin>=0
        covered=error<=margin+1e-8
        item=dict(case_id=key[0],variant=method,start_s=float(key[2]),context=int(context),node_s=float(node),
            max_abs_error_Nm=error,frozen_margin_Nm=margin,covered=int(covered),
            branch_covered_count=sum(abs(x)<=margin+1e-8 for x in residuals),
            in_observed_expanded_domain=int(domain[key]['inside']))
        all_rows.append(item);groups[(method,context,node)].append(item);trajectory[key[:2]].append(item);window_rows[key].append(item)
    nodes=set(str(h) for h in read('config/frozen_algorithm.json')['nodes_s'])
    assert set(window_nodes)==set(domain)
    assert all(value==nodes for value in window_nodes.values())
    summaries=[]
    for (method,context,node),rr in sorted(groups.items()):
        inside=[r for r in rr if r['in_observed_expanded_domain']]
        summaries.append(dict(variant=method,context=int(context),node_s=float(node),node_rows=len(rr),
            covered_rows=sum(r['covered'] for r in rr),misses=sum(1-r['covered'] for r in rr),
            observed_node_coverage=sum(r['covered'] for r in rr)/len(rr),
            branch_rows=3*len(rr),covered_branch_rows=sum(r['branch_covered_count'] for r in rr),
            in_domain_rows=len(inside),in_domain_misses=sum(1-r['covered'] for r in inside),
            largest_exceedance_Nm=max(max(0,r['max_abs_error_Nm']-r['frozen_margin_Nm']) for r in rr)))
    policies=[]
    for method in methods:
        rr=[r for r in all_rows if r['variant']==method];dd=[r for r in domain_rows if r['variant']==method]
        keys=[k for k in trajectory if k[1]==method];assert len(keys)==expected
        policies.append(dict(variant=method,trajectories=expected,windows=len(dd),node_rows=len(rr),
            covered_node_rows=sum(r['covered'] for r in rr),missed_node_rows=sum(1-r['covered'] for r in rr),
            all_nodes_covered_trajectories=sum(all(r['covered'] for r in trajectory[k]) for k in keys),
            all_nodes_covered_windows=sum(all(r['covered'] for r in window_rows[k]) for k in window_nodes if k[1]==method),
            not_confirmed_full_domain_windows=sum(not r['in_observed_expanded_domain'] for r in dd),
            confirmed_out_of_domain_windows=sum(bool(r['outside_features']) for r in dd),
            unavailable_feature_windows=sum(bool(r['unknown_features']) for r in dd)))
    def write(name,rows):
        with (ROOT/'reports'/name).open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    write(f'{stage}_empirical_node_audit.csv',all_rows)
    write(f'{stage}_empirical_domain_audit.csv',domain_rows)
    write(f'{stage}_empirical_group_summary.csv',summaries)
    report=dict(status='FROZEN_EMPIRICAL_MARGINS_APPLIED_WITHOUT_REFITTING',stage=stage,paired_tasks=expected,
        calibration_sha256=freeze['calibration_json_sha256'],policy_summaries=policies,group_summaries=summaries,
        no_cross_policy_margin_transfer=True,unknown_feature_is_not_zero=True,
        domain_availability_note='Confirmed range violations and unavailable features are separate. A feature absent for an entire policy is not imputed as zero. Full-domain membership remains unconfirmed when any feature is unavailable; this is not itself evidence of a numerical range violation.',
        scope='Observed held-command residual coverage at five discrete nodes and observed-only domain features. Includes every miss. No deterministic, probabilistic, continuous-window, closed-loop or physical safety certificate.')
    (ROOT/'reports'/f'{stage}_empirical_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='group_summaries'},ensure_ascii=True,indent=2))
if __name__=='__main__':run(sys.argv[1])
