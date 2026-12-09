"""Run only the frozen full training group, using a measured disk admission bound."""
import argparse
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import W34, guard, read, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_collect_staggered_training_v1 import collect
from g4_native_queue_runner_v3 import (CONTROL, GIB, WORK, audit_completed_job,
    available_to_start, check_sources, live_resources, previous_attempt, run, source, write_new)
from g4_native_storage_plan_v3 import footprint
from g4_staggered_native_plan_v1 import GROUPS

from g4_watchdog_repair_campaign_v1 import verify_plan_lineage

EVIDENCE = WORK / 'evidence_v3'


def train_remaining(view_path, qualification_path, budget_path, tag, maximum):
    guard()
    assert 1 <= maximum <= 149 and re.fullmatch('[a-zA-Z0-9_]+', tag)
    assert all(p.resolve().parent == EVIDENCE.resolve() for p in (view_path, qualification_path, budget_path))
    view, qual, budget = map(read, (view_path, qualification_path, budget_path))
    m7view = read(view['required_M7_view']['path'])
    check_sources(view['source_manifest']+view['independently_reused_sources']+m7view['source_manifest'])
    assert qual['schema'] == 'B_G4_STATIC_ANCHOR_REQUALIFICATION_V4'
    assert qual['single_point_requalification_passed'] and qual['other_frozen_anchor_checks_passed']
    assert not qual['original_frozen_gate_v3_pass'] and not qual['G4_pass']
    assert qual['preserved_failed_original'] == m7view['previous_failure']
    assert [(r['mesh'],r['passed']) for r in qual['comparisons']] == [(i,True) for i in range(1,7)]
    assert qual['same_gate_numeric_thresholds'] == m7view['same_gates']
    job, = m7view['jobs']
    assert previous_attempt(job)[0] == 'COMPLETED'
    audit = audit_completed_job(job)
    assert audit['passed'] and audit['rows'] == [qual['reference_mesh7']]
    profile = check_project(job)
    assert profile['native_profiles'][0]['solve_cores'] == 1
    assert budget['schema'] == 'B_G4_STAGGERED_PILOT_STORAGE_TIME_ESTIMATE_V1'
    check_sources(budget['inputs'])
    pilot = read(budget['inputs'][1]['path'])
    assert verify_plan_lineage(view_path,pilot['native_plan'])
    for job in view['jobs']:
        assert job['kind'] == 'static' and job['mesh_level'] == 1 and 1 <= job['points'] <= 8
    train_jobs = [job for job in view['jobs'] if job['group'] == GROUPS[0]]
    assert len(train_jobs) == 153
    status = [previous_attempt(job)[0] for job in train_jobs]
    assert set(status) <= {'COMPLETED','PENDING'}
    complete_before = sum(job['points'] for job,state in zip(train_jobs,status) if state == 'COMPLETED')
    assert complete_before >= pilot['new_points_verified'] == 32
    pending = status.count('PENDING')
    # Ensure the two blind stages remain unread and uncomputed throughout training.
    assert all(previous_attempt(job)[0] == 'PENDING' for job in view['jobs'] if job['group'] in GROUPS[1:])
    checkpoint = EVIDENCE / f'{tag}_training_readback.json'
    if not pending:
        collect(view_path, checkpoint)
        return
    assert not (CONTROL / 'active.lock').exists() and not (CONTROL / 'pause.native_queue').exists()
    base = live_resources()
    why, extra = available_to_start(base, base, [])
    if why:
        raise RuntimeError((why, extra))
    sample = footprint(W34)
    charged_chunk = math.ceil(1.25 * max(r['rounded_4KiB_bytes'] for r in budget['observed_static_chunks']))
    holdouts = sum(job['group'] in GROUPS[1:] for job in view['jobs'])
    forecast = sample['rounded_4KiB_bytes'] + (pending+holdouts) * charged_chunk + budget['formal_trajectory_planning_floor_bytes']
    assert forecast + GIB <= 30*GIB, ('Insufficient planning headroom for the frozen static stages',forecast)
    write_new(EVIDENCE / f'{tag}_admission.json', dict(
        schema='B_G4_STAGGERED_TRAINING_ADMISSION_V2', utc=utc(),
        sources=[source(p) for p in (view_path, qualification_path, budget_path, Path(__file__))],
        present_E=sample, accepted_static_M7_readback=profile, completed_new_points_before=complete_before,
        pending_training_chunks=pending, admitted_training_chunks=min(pending,maximum),
        pending_blind_holdout_chunks=holdouts, bytes_per_chunk_charged=charged_chunk,
        projected_bytes_after_static_and_minimum_formal=forecast, planned_cap_bytes=30*GIB,
        blind_roles_released=False, full_G4_admitted=False, G4_pass=False))
    print(f'STAGGERED_TRAINING_START {tag} {369+complete_before}/1584, pending {pending}', flush=True)
    try:
        run(view_path,tag,[GROUPS[0]],workers=1,max_new=min(pending,maximum))
    finally:
        # Also retain a precise partial readback if the queue stops for resources or native error.
        # On abrupt parent termination, the queue's per-attempt files remain the source of truth.
        if (CONTROL / tag / 'result.json').is_file() and not (CONTROL / 'active.lock').exists():
            collect(view_path, checkpoint)
    guard()


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    for name in ('view','qualify','budget'):
        p.add_argument('--'+name, type=Path, required=True)
    p.add_argument('--tag', required=True)
    p.add_argument('--max-new', type=int, default=149)
    a=p.parse_args()
    train_remaining(a.view,a.qualify,a.budget,a.tag,a.max_new)
