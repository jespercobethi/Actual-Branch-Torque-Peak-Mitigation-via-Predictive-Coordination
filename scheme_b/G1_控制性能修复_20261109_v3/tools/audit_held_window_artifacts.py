"""Independent numeric readback of saved held predictions/actuals against every CSV row."""
from pathlib import Path
import csv,json,hashlib,sys,numpy as np
from scipy.io import loadmat
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run(stage):
    expected=24 if stage=='calibration' else 80
    root=ROOT/'results'/f'{stage}_windows';files=sorted(root.glob('*.mat'))
    assert len(files)==2*expected
    checks=0;windows_count=0;nodes_count=0
    for path in files:
        done=json.loads(path.with_suffix('.DONE.json').read_text(encoding='utf-8-sig'))
        assert done['mat_sha256']==sha(path)
        source=ROOT/'results'/stage/path.name
        assert done['source_mat_sha256']==sha(source)
        data=loadmat(path,simplify_cells=True,variable_names=['windows'])['windows']
        ww=[data] if isinstance(data,dict) else list(data)
        label=path.stem;rows=list(csv.DictReader((root/f'{label}_errors.csv').open(encoding='utf-8-sig')))
        mapping={(f"{float(r['start_s']):.9f}",float(r['node_s'])):r for r in rows}
        assert len(mapping)==len(rows)
        hs=json.loads((ROOT/'config/frozen_algorithm.json').read_text(encoding='utf-8-sig'))['nodes_s']
        for w in ww:
            predicted=np.asarray(w['predictions_Nm']);actual=np.asarray(w['actual_tau_Nm']);held=np.asarray(w['held_tau_Nm'])
            assert predicted.shape==actual.shape==(3,5) and held.shape==(301,3)
            assert np.isfinite(predicted).all() and np.isfinite(actual).all() and np.isfinite(held).all()
            np.testing.assert_allclose(held[[round(h/.0001) for h in hs]].T,actual,rtol=0,atol=1e-7)
            for j,h in enumerate(hs):
                r=mapping[(f"{float(w['start_s']):.9f}",h)];error=actual[:,j]-predicted[:,j]
                stored=np.array([float(r[f'error_{i}_Nm']) for i in [1,2,3]])
                np.testing.assert_allclose(error,stored,rtol=1e-12,atol=1e-7)
                assert abs(float(r['max_abs_error_Nm'])-abs(error).max())<1e-7
                checks+=4;nodes_count+=1
            windows_count+=1
        assert done['windows']==len(ww) and done['node_rows']==len(rows)==5*len(ww)
        checks+=4
    report=dict(status='INDEPENDENT_HELD_WINDOW_ARTIFACT_READBACK_PASS',stage=stage,trajectories=len(files),windows=windows_count,node_rows=nodes_count,scalar_checks=checks,
        scope='Independent saved-number/hash/node/error readback. True dynamics replay remains the disclosed offline MATLAB audit; this is not a second independent FEA or whole alternative plant solver.')
    (ROOT/f'reports/{stage}_held_artifact_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
if __name__=='__main__':run(sys.argv[1])
