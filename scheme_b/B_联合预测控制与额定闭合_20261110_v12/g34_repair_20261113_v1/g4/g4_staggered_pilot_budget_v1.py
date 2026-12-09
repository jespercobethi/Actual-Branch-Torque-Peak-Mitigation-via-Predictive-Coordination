"""Conservative projection from the independently read-back four-plane static pilot."""
import argparse
from collections import defaultdict
from pathlib import Path
import math
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import W34, guard, read, utc
from g4_native_queue_runner_v3 import check_sources, previous_attempt, source, write_new
from g4_native_storage_plan_v3 import GIB, WORK, combine, footprint


def run(queue_path, pilot_path, output):
    guard()
    assert output.resolve().is_relative_to((WORK / 'evidence_v3').resolve())
    queue, pilot = map(read, (queue_path, pilot_path))
    assert pilot['schema'] == 'B_G4_STAGGERED_TRAINING_READBACK_V1'
    assert pilot['new_points_verified'] == 32 and pilot['unopened_new_native_holdouts']
    assert not pilot['eligible_for_staggered_model_fit'] and not pilot['G4_pass']
    assert queue['stop_reason'] == 'EXPLICIT_NEW_JOB_LIMIT' and not queue['active']
    check_sources([pilot['collector'], pilot['native_plan']])
    manifest = read(pilot['native_plan']['path'])
    check_sources(manifest['source_manifest'] + manifest['independently_reused_sources'])
    done = {r['label']: r for r in queue['completed']}
    assert len(done) == len(pilot['native_saved_one_core_readbacks']) == 4
    examples = []
    pending = defaultdict(lambda: dict(jobs=0, points=0))
    for job in manifest['jobs']:
        label = job['label']
        status, _ = previous_attempt(job)
        if label in done:
            row = done[label]
            assert job['kind'] == 'static' and job['points'] == 8 and job['mesh_level'] == 1
            assert status == row['receipt_status'] == 'COMPLETED' and row['actual_exit_code'] == 0
            check_sources(list(row['native_sources'].values()) + [row['output_log']])
            size = combine(footprint(WORK / 'native_chunks_v2' / label),
                           footprint(WORK / 'chunk_control_v2' / label))
            examples.append(dict(label=label, tilt_deg=job['tilt_deg'], temperature_C=job['temperature_C'],
                                 points=job['points'], elapsed_s=row['elapsed_s'], **size))
            continue
        assert status == 'PENDING' and job['kind'] == 'static' and job['mesh_level'] == 1
        pending[job['group']]['jobs'] += 1
        pending[job['group']]['points'] += job['points']
    assert {(r['tilt_deg'], r['temperature_C']) for r in examples} == {(20, 20), (20, 120), (21, 20), (21, 120)}
    assert sum(r['points'] for r in pending.values()) == 1465
    batch_rounded_bytes = max(r['rounded_4KiB_bytes'] for r in examples)
    batch_time = max(r['elapsed_s'] for r in examples)
    for item in pending.values():
        # Charge even a short chunk the full observed maximum plus 25%, keeping setup overhead.
        item.update(estimated_rounded_bytes=math.ceil(1.25 * batch_rounded_bytes * item['jobs']),
                    estimated_serial_hours=item['jobs'] * batch_time / 3600)
    current = footprint(W34)
    assert current['concurrent_vanished_files'] == 0
    new_static = sum(r['estimated_rounded_bytes'] for r in pending.values())
    minimum_formal_trajectory = 4 * GIB
    before_other = current['rounded_4KiB_bytes'] + new_static + minimum_formal_trajectory
    write_new(output, dict(schema='B_G4_STAGGERED_PILOT_STORAGE_TIME_ESTIMATE_V1', utc=utc(),
                           inputs=[source(p) for p in (queue_path, pilot_path, Path(__file__))],
                           observed_static_chunks=examples, present_E_workspace=current,
                           E_free_bytes=shutil.disk_usage('E:/').free,
                           pending_static=dict(pending), estimated_additional_static_bytes=new_static,
                           estimated_serial_static_hours=sum(r['estimated_serial_hours'] for r in pending.values()),
                           formal_trajectory_planning_floor_bytes=minimum_formal_trajectory,
                           estimated_total_before_remaining_loss_and_calibration_bytes=before_other,
                           remaining_30GiB_before_remaining_loss_and_calibration_bytes=30 * GIB - before_other,
                           assumptions=['One native slot, no simultaneous MATLAB.',
                                        'Bytes are rounded to 4 KiB; estimate includes 25% static reserve, not an NTFS measurement.',
                                        'Serial hours use pilot maximum per chunk; exclude pauses and retries.',
                                        'Loss map, D/C trajectories, any failures, and extra control diagnostics are unbudgeted here.'],
                           full_campaign_admitted=False, G4_pass=False))
    guard()
    print(f'STAGGERED_PILOT_BUDGET current={current["logical_bytes"]/GIB:.4f}GiB '
          f'new_static={new_static/GIB:.4f}GiB before_other={before_other/GIB:.4f}GiB {output}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('queue', 'pilot', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    run(args.queue, args.pilot, args.output)
