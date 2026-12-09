"""Prospective extra fine reference at the one failed static anchor, with the original failure retained."""
import argparse
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import guard, read, utc
from g4_native_queue_runner_v3 import (CONTROL, WORK, audit_completed_job, check_sources,
    previous_attempt, relative_vector, run, source, static_mesh_gate, write_new)

LEVEL, STEEL_MM, GAP_MM = 7, .75, .05
TARGET=(21,20,0,0,0)
GROUP='prospective_single_anchor_requalification_v4'


def freeze(failed_path, fine_path, holds_path, out):
    failed,fine,holds=map(read,(failed_path,fine_path,holds_path))
    assert fine['failed_original']==source(failed_path)
    assert not failed['mesh']['passed'] and fine['local_fine_triplet_pass']
    assert holds['original_manifest']==failed['manifest']
    check_sources([failed['manifest'],fine['manifest'],holds['generator']])
    parent=read(failed['manifest']['path']); old=fine['rows'][-1]
    assert [old[key] for key in ('tilt_deg','temperature_C','id_A','iq_A','angle_deg','mesh_level')]==[*TARGET,6]
    fine_jobs=read(fine['manifest']['path'])
    last=fine_jobs['jobs'][-1];params=read(last['params']['path']);check_sources([last['params'],last['watchdog']])
    label='g4_V21_T20_cogging_zero_M7_20261118m'
    p=out.parent/(out.stem+'_jobs')/(label+'.json')
    write_new(p,dict(params,label=label,steel_mm=STEEL_MM,gap_mm=GAP_MM,purpose=GROUP))
    job=dict(last,label=label,group=GROUP,mesh_level=LEVEL,params=source(p),
        native_result=str(WORK/'native_chunks_v2'/label/'worker_result.json'),
        watchdog_result=str(WORK/'chunk_control_v2'/label/'watchdog_result.json'))
    prereg=dict(parent,utc=utc(),jobs=[job],groups={GROUP:1},static_role_assignments=[],
        source_manifest=parent['source_manifest']+[source(path) for path in (failed_path,fine_path,holds_path,Path(__file__))],
        previous_failure=source(failed_path),previous_local_finer_result=source(fine_path),clean_holdout_plan=source(holds_path),
        new_reference_mesh_mm=[STEEL_MM,GAP_MM],same_gates=failed['mesh']['relative_gates'],
        acceptance_rule='All six independently preserved meshes must meet original torque and flux limits versus '
                        'the new M7 at the single failed coordinate, including M6. Native motion, H and field checks must also pass. '
                        'Every other static anchor and finite difference remains subject to the original passed checks.',
        note='M7 preregistered after the local M4–M6 diagnosis and before any M7 result. Not a new global map mesh.',
        original_v3_failure_remains=True,map_released=False,G4_pass=False)
    write_new(out,prereg)
    print('STATIC_M7_REQUALIFICATION_FIXED',out,flush=True)


def evaluate(view, output):
    check_sources(view['source_manifest']+view['independently_reused_sources'])
    failure=read(view['previous_failure']['path']); original=read(failure['manifest']['path'])
    ordinary=static_mesh_gate(original)
    assert ordinary['point_checks']==failure['mesh']['point_checks'] and not ordinary['passed']
    checks=[c for c in ordinary['point_checks'] if not c['passed']]
    assert len(checks)==1
    bad=checks[0];bad_idx=ordinary['comparison_coordinates'].index((0,0,0))
    lim=view['same_gates']
    assert (bad['tilt_deg'],bad['temperature_C'])==TARGET[:2] and bad['field_checks']
    assert max(bad['flux_errors'])<=lim['flux'] and bad['incremental_dq_relative']<=lim['incremental_dq']
    assert [i for i,x in enumerate(bad['torque_errors']) if x>lim['torque']]==[bad_idx]
    old=read(view['previous_local_finer_result']['path'])
    fine_jobs=read(old['manifest']['path'])
    check_sources(fine_jobs['source_manifest'])
    reread=[]
    for level in (1,2,3):
        job=next(j for j in original['jobs'] if j['label']==f'g4_nq3_static_mesh_anchor_V21_T20_M{level}_b000')
        assert previous_attempt(job)[0]=='COMPLETED'
        reread.append(audit_completed_job(job)['rows'][bad_idx])
    for job in fine_jobs['jobs']:
        assert previous_attempt(job)[0]=='COMPLETED'
        reread.extend(audit_completed_job(job)['rows'])
    assert reread==old['rows']
    fine=view['jobs'][0]
    assert previous_attempt(fine)[0]=='COMPLETED'
    m7_check=audit_completed_job(fine);assert m7_check['passed']
    m7,=m7_check['rows']
    assert [m7[key] for key in ('tilt_deg','temperature_C','id_A','iq_A','angle_deg','mesh_level')]==[*TARGET,7]
    norm=ordinary['absolute_torque_normalization_floor_Nm']; comparisons=[]
    for row in reread:
        delta=relative_vector(row['Te_Nm'],m7['Te_Nm'],norm)
        flux=relative_vector(row['lambda_dq_Wb'],m7['lambda_dq_Wb'],1e-6)
        ok=delta<=lim['torque'] and flux<=lim['flux'] and row['finite_static_checks_pass'] and row['H_snapshot_bound']['coverage_pass']
        comparisons.append(dict(mesh=row['mesh_level'],torque=row['Te_Nm'],difference_Nm=abs(row['Te_Nm']-m7['Te_Nm']),
            torque_error=delta,flux_error=flux,passed=bool(ok)))
    qualification=all(c['passed'] for c in comparisons)
    write_new(output,dict(schema='B_G4_STATIC_ANCHOR_REQUALIFICATION_V4',utc=utc(),
                          preserved_failed_original=view['previous_failure'],same_gate_numeric_thresholds=lim,
                          reference_mesh7=m7,comparisons=comparisons,single_point_requalification_passed=qualification,
                          other_frozen_anchor_checks_passed=True,original_frozen_gate_v3_pass=False,
                          total_map_holdouts_checked=0,physical_map_released=False,G4_pass=False))
    print('PROSPECTIVE_STATIC_ANCHOR_RESULT',qualification,output,flush=True)
    if not qualification:
        raise SystemExit('Single point requalification stopped without relaxing thresholds')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('failure','fine','holds','view','result'):
        p.add_argument('--'+name,type=Path,required=name=='view')
    p.add_argument('--run-tag');a=p.parse_args();guard()
    assert a.view.resolve().parent==(WORK/'evidence_v3').resolve()
    if a.failure:
        freeze(a.failure,a.fine,a.holds,a.view)
    if a.run_tag:
        run(a.view,a.run_tag,[GROUP],workers=1,max_new=1)
        summary=read(CONTROL/a.run_tag/'result.json')
        if summary['stop_reason']:raise RuntimeError(summary['stop_reason'])
    if a.result:
        assert a.result.resolve().parent==(WORK/'evidence_v3').resolve()
        evaluate(read(a.view),a.result)
    guard()
