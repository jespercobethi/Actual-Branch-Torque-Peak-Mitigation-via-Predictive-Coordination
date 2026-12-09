from pathlib import Path
import json,csv,sys
base=Path(__file__).resolve().parent.parent;root=Path(sys.argv[1]);folder=root/'evidence/g0_regression_parts'
load=lambda p:json.loads(p.read_text(encoding='utf-8-sig'))
parts=[load(folder/f'part_{i:02}.json') for i in range(1,23)]
manifest=load(root/'evidence/run_manifest.json')
assert all(x['part']==i and x['nparts']==22 and x['manifest_id']==manifest['manifest_id'] and x['all_exact'] and x['trajectories']<=8 for i,x in enumerate(parts,1))
def merge(suffix,target):
    rows=[]
    for i in range(1,23):
        with (folder/f'part_{i:02}_{suffix}.csv').open(encoding='utf-8-sig',newline='') as f:rows+=list(csv.DictReader(f))
    with (base/'evidence'/target).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    return rows
signals=merge('signals','physical_and_control_regression.csv');diagnostics=merge('diagnostics','corrected_diagnostic_audit.csv')
assert len(diagnostics)==len({(x['stage'],x['file']) for x in diagnostics})==176
assert len(signals)==176*(17+16) and len({(x['stage'],x['file'],x['kind'],x['field']) for x in signals})==len(signals)
for x in signals:assert x['exact_equal'] in ['1','true','True']
totals=['trajectories','physical_checks','controller_checks','diagnostic_mismatches','new_false_feasible','guard_validation_trajectories','corrected_tight_false_feasible','corrected_raw_false_feasible','guard_vector_interventions']
r={k:sum(x[k] for x in parts) for k in totals};r.update(all_exact=True,maximum_physical_difference=max(x['maximum_physical_difference'] for x in parts),comparison_processes=22,max_files_per_process=max(x['trajectories'] for x in parts))
assert r['trajectories']==176 and r['physical_checks']==2992 and r['controller_checks']==2816 and r['corrected_tight_false_feasible']==9974 and r['corrected_raw_false_feasible']==840 and r['diagnostic_mismatches']==r['new_false_feasible']==0
(base/'evidence/G0_full_regression.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(r)
