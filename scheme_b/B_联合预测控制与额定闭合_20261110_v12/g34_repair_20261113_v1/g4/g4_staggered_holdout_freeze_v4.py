"""Preserve complete equally spaced holdout rings, excluding previously solved coordinates."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import R34, guard, read, utc
from g4_native_queue_runner_v3 import WORK, audit_completed_job, check_sources, previous_attempt, source, write_new

PERIOD_DEG = 20.
RING_OFFSETS = (.5, .25, .75, .3125, .6875)
MOTORS = {20, 21}


def key(temperature, point):
    angle = round(point['angle_deg'] % PERIOD_DEG, 10) % PERIOD_DEG
    return temperature, round(point['id_A'], 10), round(point['iq_A'], 10), angle


def snapshot_seen(manifest):
    # Exclude on either motor and on any mesh; all geometries seen in selection also exclude the coordinate.
    seen = set()
    reusable = {}
    provenance = {}

    def add_seen(path, rows, default_temperature=None):
        for row in rows:
            temperature = row.get('temperature_C', default_temperature)
            if temperature is None:
                raise ValueError(f'Unknown temperature for known static observation: {path}')
            seen.add(key(temperature, row))
        provenance[str(path)] = source(path)

    def add_reuse(row):
        coord = key(row['temperature_C'], row)
        motor = row['tilt_deg']
        if row['mesh_level'] == 1 and row['finite_static_checks_pass'] and row['H_snapshot_bound']['coverage_pass']:
            reusable.setdefault((motor, coord), row['raw_waveform'])

    for row in manifest['independently_reused_rows']:
        seen.add(key(row['temperature_C'], row))
        add_reuse(row)
    for job in manifest['jobs']:
        if job['kind'] != 'static' or previous_attempt(job)[0] != 'COMPLETED':
            continue
        result = audit_completed_job(job)
        assert result['passed']
        add_seen(Path(job['native_result']), result['rows'])
        for row in result['rows']:
            add_reuse(row)
    for path in sorted((WORK/'native_chunks_v2').glob('*/worker_result.json')):
        add_seen(path, read(path)['points'])
    for name in ('g4_candidate_periodic_v1', 'g4_fast_singlecore_v1', 'g4_fast_variation_v1',
                 'g4_ref_T20_map_v1', 'g4_ref_T20_map_v1_partial', 'g4_ref_T120_map_v1_partial'):
        path = R34 / (name+'.json')
        add_seen(path, read(path)['points'], default_temperature=20 if name.startswith('g4_fast_') else None)
    path = R34 / 'g4_zero_speed_method_v1.json'
    add_seen(path, [dict(id_A=0, iq_A=80, angle_deg=row['angle_deg']) for row in read(path)['points']], 20)
    return seen, reusable, list(provenance.values())


def freeze(manifest_path, proposal_path, output):
    manifest, plan = map(read, (manifest_path, proposal_path))
    check_sources(manifest['source_manifest']+manifest['independently_reused_sources']+[plan['source_manifest'], plan['source']])
    assert plan['source_manifest'] == source(manifest_path)
    assert set(manifest['motors']) == MOTORS and set(RING_OFFSETS).isdisjoint({.125,.375,.625,.875,0})
    seen, reusable, obs = snapshot_seen(manifest)
    training = plan['training_coordinates_each_temperature_and_motor']
    train = {key(t, row) for t in (20,120) for row in training}
    assert len(train) == 792 == 2*len(training)
    proposal_rings = defaultdict(list)
    for row in plan['distinct_unopened_angle_holdout_coordinates_each_motor']:
        proposal_rings[(row['temperature_C'], row['iq_A'])].append(row)
    angle_holdouts, revised = [], []
    for (temperature, q), old in sorted(proposal_rings.items()):
        assert len(old) == 12
        blocked = [row['angle_deg'] for row in old if key(temperature,row) in seen | train]
        for offset in RING_OFFSETS:
            pts = [dict(temperature_C=temperature, id_A=0, iq_A=q, angle_deg=(k+offset)*PERIOD_DEG/12)
                   for k in range(12)]
            if all(key(temperature,p) not in seen | train for p in pts):
                break
        else:
            raise ValueError(f'No independent equally spaced ring {temperature}, {q}')
        angle_holdouts.extend(pts)
        revised.append(dict(temperature_C=temperature, iq_A=q, blocked_midpoint_angles_deg=blocked,
                            accepted_phase_offset_steps=offset, entire_ring_shifted=offset != .5))

    t80_by_motor = {motor: [row['point'] for row in manifest['static_role_assignments']
                            if row['role']=='map_holdout_T80' and row['tilt_deg']==motor] for motor in MOTORS}
    assert t80_by_motor[20] == t80_by_motor[21] and len(t80_by_motor[20]) == 45
    t80 = t80_by_motor[20]
    hold = {key(row['temperature_C'],row) for row in angle_holdouts} | {key(80,row) for row in t80}
    assert hold.isdisjoint(seen) and hold.isdisjoint(train) and len(hold)==len(angle_holdouts)+len(t80)==141

    reuses, new_train = [], []
    counts = Counter()
    for tilt in sorted(MOTORS):
        for temperature in (20,120):
            for pt in training:
                loc = key(temperature,pt)
                entry = dict(tilt_deg=tilt, temperature_C=temperature, **{n:pt[n] for n in ('id_A','iq_A','angle_deg')})
                raw = reusable.get((tilt,loc))
                stage = 'reused' if raw else 'new'
                countkey = f'{stage}_V{tilt}_T{temperature}'
                counts[countkey] += 1
                if raw:
                    check_sources([raw]); reuses.append(dict(entry, raw_waveform=raw))
                else:
                    new_train.append(entry)
    assert len(new_train)+len(reuses)==1584
    selected_layout = plan['conditional_recommended_layout']
    rank = [row for row in plan['all_layout_rank_trials'] if row['layout']==selected_layout]
    assert all(row['full_rank_in_all_training_folds'] and row['total_terms_including_gauge']<=256 for row in rank)
    result = dict(schema='B_G4_STAGGERED_HOLDOUT_FREEZE_V4', utc=utc(),
        original_manifest=source(manifest_path), prior_coordinate_rank_proposal=source(proposal_path), generator=source(__file__),
        known_coordinate_provenance=obs, previous_probes_closed_at_freeze=True, known_distinct_static_coordinates=len(seen),
        prior_known_geometry_select_ring_unusable_for_fresh_validation=True, controlled_20_degree_period_coordinates=True,
        selected_layout=selected_layout, ranked_full_and_training_fold_rank=rank,
        shared_training_points_per_motor_and_endpoint_temperature=396, training_counts=counts,
        reused_training=reuses, new_training=new_train, fresh_angle_holdouts_each_motor=angle_holdouts,
        angle_ring_audit=revised, fresh_T80_holdouts_each_motor=t80, full_holdout_count_two_motors=2*len(hold),
        reuse_only_completed_verified_M1=True, holdout_coordinates_disjoint_from_known_static_observations_and_training=True,
        strict_scope='Frozen choice of coordinates and reuse only. No native results, model residuals, or release follow from this file.',
        original_map_gate_replaced=False, native_jobs_started=0, G4_pass=False)
    write_new(output,result)
    print('STAGGERED_HOLDOUT_FROZEN', len(reuses), len(new_train), 2*len(hold),
          [row for row in revised if row['entire_ring_shifted']], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for name in ('manifest','proposal','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    guard()
    assert args.output.resolve().is_relative_to((WORK/'evidence_v3').resolve())
    freeze(args.manifest,args.proposal,args.output)
    guard()
