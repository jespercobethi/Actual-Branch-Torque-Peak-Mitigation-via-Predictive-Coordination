from pathlib import Path
from datetime import datetime, timezone
import io, json, csv, hashlib, gc
import numpy as np
from scipy.io import loadmat

diagnostics = Path(__file__).resolve().parent
base = diagnostics.parent
out = diagnostics/'persistent_numerical_audit'
original = base.parent/'week4_20261026_v1'
fresh = base/'runs/numerical_session_v10_20261107'
assert (fresh/'evidence/NUMERICAL_PRODUCER_DONE.json').exists(), 'Numerical producer has not completed'
assert not out.exists(), 'Preserve prior persistent numerical audit results'
out.mkdir()
stages = ['observed_baselines','ablations','development','calibration','context_development','validation']
physical = ['t','x','beta','beta_dot','beta_ref','tau','Te','Ud','Uq','iq_ref','energy','capacity_true','capacity_reported','iq_ref_requested','measurements','load','voltage_saturated']
control = ['U_requested','estimated_branch_torque','vref','request','feasible','rho','shortfall','authority','beta_governed','disturbance_accel','b_node_predictions','w4_context','w4_margin_Nm','w4_blend','w4_task_block','w4_monitor_block']
diagnostics, signals, comparisons, hashes = [], [], [], []
progress_path = out/'readonly_audit_progress.json'

def read_mat(path, role):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    hashes.append(dict(role=role, path=str(path), bytes=len(data), sha256=digest))
    return loadmat(io.BytesIO(data), variable_names=['r'], struct_as_record=False, squeeze_me=True, mat_dtype=True)['r'], digest

def same(a, b):
    if hasattr(a, '_fieldnames'):
        return hasattr(b, '_fieldnames') and a._fieldnames == b._fieldnames and all(same(getattr(a,k),getattr(b,k)) for k in a._fieldnames)
    if isinstance(a, np.ndarray) or isinstance(b, np.ndarray):
        a, b = np.asarray(a), np.asarray(b)
        if a.shape != b.shape or a.dtype != b.dtype:
            return False
        if a.dtype == object:
            return all(same(x,y) for x,y in zip(a.flat,b.flat))
        if a.dtype.kind in 'biufc':
            return bool(np.array_equal(a,b,equal_nan=True))
        return bool(np.array_equal(a,b))
    if isinstance(a, (int,float,complex,np.number)) and isinstance(b, (int,float,complex,np.number)):
        return type(a) == type(b) and (a == b or (np.isnan(a) and np.isnan(b)))
    return type(a) == type(b) and a == b

def stacked(motion, field):
    return np.stack([np.asarray(getattr(d,field)) for d in motion])

def independent(motion):
    pred = stacked(motion,'b_node_predictions')
    margin = stacked(motion,'w4_margin_Nm')
    assert pred.shape == margin.shape and np.isfinite(pred).all() and np.isfinite(margin).all() and (margin>=0).all()
    axes = tuple(range(1,pred.ndim))
    raw = np.maximum(0, np.max(np.abs(pred)-80000, axis=axes))
    tight = np.maximum(0, np.max(np.abs(pred)+margin-80000, axis=axes))
    numerical_failure = np.asarray([bool(d.w3_numeric_failure) for d in motion])
    flag = (tight <= .02) & ~numerical_failure
    return raw, tight, flag

def save_csv(name, rows):
    if not rows:
        return
    with (out/name).open('w',encoding='utf-8-sig',newline='') as file:
        writer=csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)

count = 0
try:
    for stage in stages:
        for path in sorted((original/'results'/stage).glob('*.mat')):
            if '.partial' in path.name:
                continue
            r, old_hash = read_mat(path,'frozen_original')
            motion = np.atleast_1d(r.motion)
            raw, tight, flag = independent(motion)
            old_flag=np.asarray([bool(d.w3_final_tight_hard_feasible) for d in motion])
            variant=str(r.b_variant)
            row=dict(stage=stage,file=path.name,variant=variant,updates=len(motion),
                     legacy_false_tight_feasible=int(np.count_nonzero(old_flag & (tight>.02))),
                     legacy_false_raw_feasible=int(np.count_nonzero(old_flag & (raw>.02))),
                     corrected_feasible_by_frozen_trace_algebra=int(flag.sum()),
                     raw_excess_peak_Nm=float(raw.max()),tightened_excess_peak_Nm=float(tight.max()))
            diagnostics.append(row)
            new_path=fresh/'results'/stage/path.name
            if new_path.exists():
                q,new_hash=read_mat(new_path,'fresh_persistent_v10_numerical_only')
                done=json.loads(new_path.with_name(new_path.stem+'_DONE.json').read_text(encoding='utf-8-sig'))
                assert done['mat_sha256']==new_hash
                for field in physical:
                    eq=same(getattr(r,field),getattr(q,field))
                    signals.append(dict(stage=stage,file=path.name,kind='physical',field=field,exact_equal=bool(eq)))
                new_motion=np.atleast_1d(q.motion)
                assert len(motion)==len(new_motion)
                for field in control:
                    eq=same(stacked(motion,field),stacked(new_motion,field))
                    signals.append(dict(stage=stage,file=path.name,kind='controller',field=field,exact_equal=bool(eq)))
                qraw,qtight,qflag=independent(new_motion)
                errors=int(np.count_nonzero(stacked(new_motion,'b_nominal_output_excess_Nm')!=qraw))
                errors+=int(np.count_nonzero(stacked(new_motion,'w3_tightened_excess_Nm')!=qtight))
                errors+=int(np.count_nonzero(stacked(new_motion,'w3_final_tight_hard_feasible')!=qflag))
                new_false=int(np.count_nonzero(stacked(new_motion,'w3_final_tight_hard_feasible') & (qtight>.02)))
                comparisons.append(dict(stage=stage,file=path.name,diagnostic_mismatches=errors,new_false_feasible=new_false,
                                        frozen_sha256=old_hash,fresh_sha256=new_hash))
                del q,new_motion,qraw,qtight,qflag
            count+=1
            progress=dict(status='RUNNING',frozen_trajectories_audited=count,fresh_trajectories_compared=len(comparisons),
                          updated_utc=datetime.now(timezone.utc).isoformat(),full_G0_pass=False)
            progress_path.write_text(json.dumps(progress,indent=2),encoding='utf-8')
            if count%8==0:
                print(f'READONLY_AUDIT frozen={count}/176 fresh_pairs={len(comparisons)}',flush=True)
            del r,motion,raw,tight,flag,old_flag
            gc.collect()
    guard=[r for r in diagnostics if r['stage']=='validation' and r['variant'].startswith('guard')]
    result=dict(status='NUMERICAL_ARRAY_SUBGATE_PASS_OVERALL_G0_OPEN', frozen_trajectories=count,
                frozen_guard_validation_trajectories=len(guard),
                frozen_legacy_false_tight_feasible=sum(r['legacy_false_tight_feasible'] for r in guard),
                frozen_legacy_false_raw_feasible=sum(r['legacy_false_raw_feasible'] for r in guard),
                fresh_trajectories_compared=len(comparisons),
                physical_array_checks=sum(r['kind']=='physical' for r in signals),
                controller_array_checks=sum(r['kind']=='controller' for r in signals),
                nonexact_arrays=sum(not r['exact_equal'] for r in signals),
                fresh_diagnostic_mismatches=sum(r['diagnostic_mismatches'] for r in comparisons),
                fresh_new_false_feasible=sum(r['new_false_feasible'] for r in comparisons),
                physical_or_control_parameters_retuned=False,
                persistent_single_process_production=True,
                individual_simulation_exit_codes_assessed=False, process_exit_stability_verified=False,
                full_176_rerun_completed=True, full_G0_pass=False,
                evidence_scope='Independent exact array and diagnostic comparison of all 176 fresh persistent-session trajectories. Overall G0 remains open because process exit stability is not assessed.',
                finished_utc=datetime.now(timezone.utc).isoformat())
    assert count==176 and len(guard)==64 and result['frozen_legacy_false_tight_feasible']==9974 and result['frozen_legacy_false_raw_feasible']==840
    assert result['fresh_trajectories_compared']==176 and result['nonexact_arrays']==result['fresh_diagnostic_mismatches']==result['fresh_new_false_feasible']==0
    save_csv('frozen_nominal_prediction_audit.csv',diagnostics)
    save_csv('fresh_signal_comparison.csv',signals)
    save_csv('fresh_diagnostic_comparison.csv',comparisons)
    (out/'readonly_source_hashes.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'readonly_audit_result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    progress_path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True),flush=True)
except Exception as error:
    save_csv('frozen_nominal_prediction_audit_partial.csv',diagnostics)
    save_csv('fresh_signal_comparison_partial.csv',signals)
    (out/'readonly_audit_failure.json').write_text(json.dumps(dict(status='FAILED',error=str(error),frozen_processed=count,fresh_pairs=len(comparisons),full_G0_pass=False),indent=2),encoding='utf-8')
    raise
