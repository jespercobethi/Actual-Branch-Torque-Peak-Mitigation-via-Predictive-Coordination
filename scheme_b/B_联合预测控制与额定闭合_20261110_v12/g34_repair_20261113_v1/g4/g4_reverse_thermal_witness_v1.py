"""Release only finite thermal witness traces; never override the frozen map gate."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import guard, read, utc
from g4_native_queue_runner_v3 import (CONTROL, WORK, audit_completed_job, check_sources,
    loss_time_anchor_gate, previous_attempt, run, source, static_mesh_gate, write_new)

ANCHOR = 'loss_temporal_anchor'
COARSE = 'loss_corner_coarse'
FINE = 'loss_corner_fine'
EVIDENCE = WORK / 'evidence_v3'


def prepare(parent_path, failure_path, refinement_path, output):
    parent, failure, refinement = map(read, (parent_path, failure_path, refinement_path))
    check_sources(parent['source_manifest'] + parent['independently_reused_sources'] +
                  [failure['manifest'], refinement['manifest'], refinement['failed_original']])
    assert failure['manifest'] == parent['parent_manifest']
    assert refinement['failed_original'] == source(failure_path)
    assert not failure['mesh']['passed'] and not refinement['original_mesh_gate_pass']
    assert json.loads(json.dumps(static_mesh_gate(parent))) == failure['mesh']
    assert refinement['local_fine_triplet_pass'] and all(row['passes_same_threshold'] for row in refinement['comparisons'])
    positive = loss_time_anchor_gate(parent)
    assert positive['passed']
    jobs = [job for job in parent['jobs'] if job['group'] in (ANCHOR, COARSE, FINE)]
    assert len(jobs) == 8 and set(parent['motors']) == {20, 21}
    parent_full = read(parent['parent_manifest']['path'])
    expected = {job['label']: job for job in parent_full['jobs']}
    design = set()
    for job in jobs:
        assert job == expected[job['label']] and job['kind'] == 'loss'
        check_sources([job['params'], job['watchdog']])
        params = read(job['params']['path'])
        points = params['points']; dt = params['dt_s']
        sign = 1 if job['group'] == ANCHOR else -1
        assert params['temperature_C'] == 120 and points == [dict(id_A=0, iq_A=82, rpm=sign*500)]
        assert (params['steel_mm'], params['gap_mm']) == (5, .5)
        if job['group'] != ANCHOR:
            assert params['native_cores'] == 1
        assert (job['group'] == COARSE and dt == .0001) or (job['group'] == FINE and dt == .00005) or job['group'] == ANCHOR
        design.add((job['tilt_deg'], sign, dt))
    assert design == {(tilt, sign, dt) for tilt in (20, 21) for sign in (-1, 1) for dt in (.0001, .00005)}
    view = dict(parent, utc=utc(), source_manifest=parent['source_manifest'] + [source(path) for path in
                (parent_path, failure_path, refinement_path, Path(__file__))],
                thermal_view_parent=source(parent_path), retained_static_failure=source(failure_path),
                independent_fine_mesh_diagnosis=source(refinement_path), positive_time_gate=positive,
                jobs=jobs, static_role_assignments=[], groups={ANCHOR: 4, COARSE: 2, FINE: 2},
                finite_thermal_witness_only=True, static_gate_replaced=False,
                signed_domain_loss_release=False, G4_pass=False, real_thermal_rating_pass=False,
                causal_scope='Hot steady rotating imposed-current losses are sampled in native projects. '
                            'This does not require fitting the cold static map. The map gate stays failed.')
    write_new(output, view)
    print('THERMAL_REVERSE_VIEW_FROZEN', output, flush=True)


def collect(view_path, output):
    view = read(view_path)
    assert view['finite_thermal_witness_only'] and not view['static_gate_replaced']
    check_sources(view['source_manifest'] + view['independently_reused_sources'])
    details = []
    for job in view['jobs']:
        if previous_attempt(job)[0] != 'COMPLETED':
            raise RuntimeError('Native trace incomplete: ' + job['label'])
        details.append(audit_completed_job(job))
    cases = [item['loss'] for item in details]
    assert len(cases) == 8
    assert {(row['tilt_deg'], row['rpm'], row['time_step_s']) for row in cases} == {
        (tilt, rpm, dt) for tilt in (20, 21) for rpm in (-500, 500) for dt in (.0001, .00005)}
    reverse_time = loss_time_anchor_gate(dict(view, jobs=[dict(job, group=ANCHOR) for job in view['jobs']
                                                          if job['group'] in (COARSE, FINE)]))
    max_sample_deltas = []
    for tilt in (20, 21):
        for rpm in (-500, 500):
            pair = {row['time_step_s']: row for row in cases if (row['tilt_deg'], row['rpm']) == (tilt, rpm)}
            deltas = {}
            for name in ('stator_core_W', 'rotor_core_W', 'PM_eddy_W'):
                coarse = pair[.0001]['samples'][name]['maximum']; fine = pair[.00005]['samples'][name]['maximum']
                deltas[name] = abs(coarse-fine) / max(abs(fine), 1e-4)
            max_sample_deltas.append(dict(tilt_deg=tilt, rpm=rpm, relative_max_sample_differences=deltas))
    valid = all(detail['passed'] for detail in details) and reverse_time['passed'] and view['positive_time_gate']['passed']
    write_new(output, dict(schema='B_G4_NATIVE_SIGNED_LOSS_READONLY_AUDIT_V3', utc=utc(),
        execution_view=source(view_path), cases=cases, positive_time_gate=view['positive_time_gate'],
        reverse_time_gate=reverse_time, sampled_maximum_temporal_diagnostics=max_sample_deltas,
        complete_numeric_cases=sum(detail['passed'] for detail in details), same_threshold_pass=valid,
        finite_thermal_witness_only=True, continuous_domain_bound=False, release=False,
        real_thermal_rating_pass=False, G4_pass=False))
    print('THERMAL_REVERSE_RECHECK', valid, output, flush=True)
    if not valid:
        raise SystemExit('Reverse witness numerical gate failed; keep all raw evidence')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--view', type=Path, required=True)
    p.add_argument('--parent', type=Path)
    p.add_argument('--failure', type=Path)
    p.add_argument('--refinement', type=Path)
    p.add_argument('--run-tag')
    p.add_argument('--audit', type=Path)
    opts = p.parse_args()
    guard()
    assert opts.view.resolve().is_relative_to(EVIDENCE.resolve())
    if opts.parent:
        prepare(opts.parent, opts.failure, opts.refinement, opts.view)
    if opts.run_tag:
        view = read(opts.view)
        assert view['finite_thermal_witness_only'] and not view['static_gate_replaced']
        assert loss_time_anchor_gate(view)['passed']
        run(opts.view, opts.run_tag, [COARSE, FINE], workers=1, max_new=4)
        terminal = read(CONTROL / opts.run_tag / 'result.json')
        if terminal['stop_reason']:
            raise RuntimeError(terminal['stop_reason'])
    if opts.audit:
        assert opts.audit.resolve().is_relative_to(EVIDENCE.resolve())
        collect(opts.view, opts.audit)
    guard()
