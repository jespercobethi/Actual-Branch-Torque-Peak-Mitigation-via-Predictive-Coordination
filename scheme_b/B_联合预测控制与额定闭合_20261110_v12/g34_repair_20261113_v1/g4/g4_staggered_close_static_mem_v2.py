"""Fail-closed staged static-map qualification on the prospective staggered coordinates."""
from collections import defaultdict
import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import D34, W34, guard, read, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_certify_coenergy_cells_v3 import certify
from g4_collect_staggered_training_v1 import row_key
from g4_fit_native_coenergy_v3 import PROTOCOL, canonical_hash, evaluate_H, make_model, metrics
from g4_fit_native_coenergy_v4 import GEOMETRY
from g4_native_queue_runner_v3 import (CONTROL, GIB, WORK, audit_completed_job, available_to_start,
    check_sources, live_resources, previous_attempt, run, source, static_mesh_gate, write_new)
from g4_native_storage_plan_v3 import footprint
from g4_staggered_fit_v1 import MOTORS, TEMPERATURES, candidates_from_training, coordinates_exact
from g4_staggered_native_plan_v1 import GROUPS

from g4_watchdog_repair_campaign_v1 import verify_plan_lineage

EVIDENCE = WORK / 'evidence_v3'
FREEZE_SCHEMA = 'B_G4_STAGGERED_STATIC_TRAINING_COEFFICIENT_LOCK_V1'
MODEL_FIELDS_NOT_IN_NOMINAL_HASH = {'nominal_model_sha256','actual_parameter_contract_sha256','actual_realization_sha256'}


def verify_model_hash(model):
    return canonical_hash({k:v for k,v in model.items() if k not in MODEL_FIELDS_NOT_IN_NOMINAL_HASH}) == model['nominal_model_sha256']


def actual_material():
    rows = {r['tilt_deg']:r for r in read(GEOMETRY)['motors'] if r['tilt_deg'] in MOTORS}
    material = {m:r['derived'] for m,r in rows.items()}
    assert set(material) == set(MOTORS) and len({d['design_id'] for d in material.values()}) == 2
    for m,row in rows.items():
        d = material[m]
        assert d['design_id'] == row['config']['design_id']
        assert d['rotor_inertia_kg_m2'] > 0 and d['Rs_phase_20C_ohm'] > 0
    for field in ('Rs_phase_20C_ohm','copper_mass_kg','stator_steel_mass_kg','rotor_steel_mass_kg','magnet_mass_kg'):
        assert material[20][field] == material[21][field]
    return material


def fit_gate(score, limits, n_rings):
    rings = [r for r in score['torque_sample_means'] if r['count'] == 12]
    assert len(rings) == n_rings
    return dict(flux=score['maximum_flux_vector_relative'] <= limits['flux_vector_max_relative'],
                torque_pointwise=score['maximum_torque_on_training_peak_normalized']
                    <= limits['torque_pointwise_on_motor_native_peak_scale_max_relative'],
                torque_angular_mean=all(r['mean_torque_relative'] <=
                    limits['torque_angular_mean_on_same_signed_condition_max_relative'] for r in rings))


def ensure_sealed_sources(snapshot, view_path):
    view = read(view_path)
    assert snapshot['schema'] == 'B_G4_STAGGERED_TRAINING_READBACK_V1'
    assert snapshot['native_plan'] == source(view_path) and snapshot['staggered_coordinate_plan'] == view['freeze_plan']
    assert snapshot['eligible_for_staggered_model_fit'] and snapshot['unopened_new_native_holdouts']
    assert not snapshot['physical_G4_release'] and not snapshot['G4_pass']
    assert snapshot['hash_and_native_axes_verified_reused_points'] == 369 and snapshot['new_points_verified'] == 1215
    assert snapshot['native_training_status_counts'] == {'COMPLETED':153}
    check_sources([snapshot['collector'],snapshot['native_plan'],snapshot['staggered_coordinate_plan']]
                  + view['source_manifest'] + view['independently_reused_sources'])
    train_jobs = {row['label']:row for row in view['jobs'] if row['group'] == GROUPS[0]}
    readbacks = {row['label']:row for row in snapshot['native_saved_one_core_readbacks']}
    assert len(train_jobs) == len(readbacks) == 153 and set(train_jobs) == set(readbacks)
    for item in snapshot['training_jobs']:
        job = train_jobs[item['label']]
        assert previous_attempt(job) == (item['stage'], item['watchdog'])
        assert item['stage'] == 'COMPLETED' and len(readbacks[item['label']]['native_profiles']) == job['points']
        result = readbacks[item['label']]
        assert result['steel_mm'] == 5 and result['gap_mm'] == .5 and result['mesh_level'] == 1
        assert all(p['solve_cores'] == 1 for p in result['native_profiles'])
        check_sources(list(item['watchdog'].values()) + [result['run_project']]
                      + [p['native_profile'] for p in result['native_profiles']])
    measured = snapshot['measured_training_points']
    assert len(measured) == len({row_key(r) for r in measured}) == 1584
    assert all(r['finite_static_checks_pass'] and r['H_snapshot_bound']['coverage_pass'] and r['mesh_level'] == 1 for r in measured)
    check_sources(r['raw_waveform'] for r in measured)
    holdouts = read(view['freeze_plan']['path'])
    layout = read(holdouts['prior_coordinate_rank_proposal']['path'])
    check_sources([holdouts['prior_coordinate_rank_proposal'],layout['source'],layout['fit_method_reference']])
    assert holdouts['holdout_coordinates_disjoint_from_known_static_observations_and_training']
    return view, holdouts, layout, measured


def freeze_training(view_path, train_path, qualify_path, out):
    guard()
    snapshot, q = map(read,(train_path,qualify_path))
    view, holdouts, layout, measured = ensure_sealed_sources(snapshot,view_path)
    assert all(previous_attempt(job)[0] == 'PENDING' for job in view['jobs'] if job['group'] in GROUPS[1:])
    m7 = read(view['required_M7_view']['path'])
    assert q['schema'] == 'B_G4_STATIC_ANCHOR_REQUALIFICATION_V4'
    assert q['single_point_requalification_passed'] and q['other_frozen_anchor_checks_passed']
    assert q['preserved_failed_original'] == m7['previous_failure']
    check_sources([q['preserved_failed_original'],holdouts['original_manifest']])
    prior = read(q['preserved_failed_original']['path'])
    mesh = static_mesh_gate(read(holdouts['original_manifest']['path']))
    # The older v3 failure was exactly one torque check, not an incremental-H check.
    assert not mesh['passed'] and mesh['point_checks'] == prior['mesh']['point_checks']
    assert all(row['field_checks'] and row['incremental_dq_relative'] <= mesh['relative_gates']['incremental_dq']
               for row in mesh['point_checks'])

    protocol = read(PROTOCOL)
    reference = source(train_path)
    material = actual_material()
    planes = {(m,t):[r for r in measured if (r['tilt_deg'],r['temperature_C']) == (m,t)]
              for m in MOTORS for t in TEMPERATURES}
    for value in planes.values():
        coordinates_exact(value,layout)
    peaks = {str(m): max(abs(r['Te_Nm']) for r in measured if r['tilt_deg'] == m) for m in MOTORS}
    assert all(p > 0 for p in peaks.values())
    rank, options = candidates_from_training(planes,layout,protocol)
    attempts = []
    chosen = None
    for option in rank:
        models = {str(m):make_model(option,m,protocol,material[m],reference) for m in MOTORS}
        screens = {label:certify(model) for label,model in models.items()}
        attempts.append(dict(basis=option['basis'],terms=option['term_count'],domain=screens,
                             passed=all(x['passed'] for x in screens.values())))
        if attempts[-1]['passed']:
            chosen = models
            break
    limits = protocol['fit_diagnostic_gates']
    training_checks = {}
    for label, model in (chosen or {}).items():
        assert verify_model_hash(model)
        score = metrics(model,[r for r in measured if r['tilt_deg'] == int(label)],protocol,peaks[label])
        gates = fit_gate(score,limits,2*3*11)
        diff = evaluate_H(model,mesh)
        assert len(diff) == 2
        gates['differential_H'] = all(r['Frobenius_relative_difference'] <= limits['anchor_differential_H_frobenius_relative'] for r in diff)
        training_checks[label] = dict(metrics=score,differential_H=diff,gates=gates,passed=all(gates.values()))
    passed = bool(chosen) and all(v['passed'] for v in training_checks.values())
    sources = dict(plan=source(view_path), training=reference, qualification=source(qualify_path),
        geometry=source(GEOMETRY), fit_protocol=source(PROTOCOL), parent_G4_protocol=source(D34/'g4_experiment_protocol_root_v2.json'))
    implementation = [source(Path(__file__)),source(Path(__file__).with_name('g4_staggered_fit_v1.py')),
                      source(Path(__file__).with_name('g4_fit_native_coenergy_v3.py')),
                      source(Path(__file__).with_name('g4_certify_coenergy_cells_v3.py')),
                      source(Path(__file__).with_name('g4_audit_native_setup_readback_v3.py'))]
    write_new(out,dict(schema=FREEZE_SCHEMA,utc=utc(),status='SEALED_STATIC_MODEL' if passed else
                      'TRAINING_DIAGNOSTIC_FAILED_RETAINED_NO_HOLDOUT_OPEN',
        sources=sources, implementation=implementation, exact_training_table_sha256=canonical_hash(measured),
        frozen_coordinate_layout=holdouts['prior_coordinate_rank_proposal'], training_cv=options, feasibility_trials=attempts,
        selected_basis=attempts[-1]['basis'] if chosen else None, models=chosen or {},
        model_full_hashes={key:canonical_hash(model) for key,model in (chosen or {}).items()},
        training_scales_peak_Nm=peaks, before_holdout_training_gates=training_checks,
        sealed_coefficient_candidate_for_holdouts=passed, no_native_holdout_results_accessed=True,
        compare_torque_native_peak_and_angular_mean_with_unchanged_limits=True,
        static_map_pass=False, physical_G4_release=False,G4_pass=False))
    print('G4_STATIC_TRAINING_SEAL',passed,out,flush=True)
    guard()
    if not passed:
        raise SystemExit('Training or differential-H gates failed; retain evidence and do not dispatch holdouts.')


def authority(lock_path, view_path):
    lock = read(lock_path)
    assert lock['schema'] == FREEZE_SCHEMA and lock['status'] == 'SEALED_STATIC_MODEL'
    assert lock['sealed_coefficient_candidate_for_holdouts'] and lock['no_native_holdout_results_accessed']
    assert not lock['physical_G4_release'] and not lock['G4_pass']
    check_sources(list(lock['sources'].values()) + lock['implementation'])
    assert lock['sources']['plan'] == source(view_path)
    assert lock['sources']['fit_protocol'] == source(PROTOCOL)
    snapshot = read(lock['sources']['training']['path'])
    assert snapshot['schema'] == 'B_G4_STAGGERED_TRAINING_READBACK_V1' and snapshot['eligible_for_staggered_model_fit']
    assert snapshot['native_plan'] == source(view_path)
    table = snapshot['measured_training_points']
    assert len(table) == 1584 and canonical_hash(table) == lock['exact_training_table_sha256']
    assert set(lock['models']) == {'20','21'} and all(verify_model_hash(m) for m in lock['models'].values())
    assert lock['model_full_hashes'] == {k:canonical_hash(m) for k,m in lock['models'].items()}
    assert set(lock['before_holdout_training_gates']) == {'20','21'}
    assert all(row['passed'] for row in lock['before_holdout_training_gates'].values())
    return lock


def solve_holdouts(view_path, lock_path, budget_path, tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag) and not (CONTROL/'active.lock').exists()
    lock = authority(lock_path,view_path)
    view, budget = map(read,(view_path,budget_path))
    check_sources(budget['inputs'])
    assert verify_plan_lineage(view_path,read(budget['inputs'][1]['path'])['native_plan'])
    jobs = [j for j in view['jobs'] if j['group'] in GROUPS[1:]]
    assert len(jobs) == 36 and sum(j['points'] for j in jobs) == 282
    statuses = [previous_attempt(j)[0] for j in jobs]
    assert set(statuses) <= {'PENDING','COMPLETED'}
    for job,state in zip(jobs,statuses):
        if state == 'COMPLETED':
            # A resumed holdout must already be bound to this exact coefficient lock.
            matches = [read(p) for p in EVIDENCE.glob('*_holdout_admission.json')]
            assert any(m['preholdout_coefficient_lock'] == source(lock_path) and job['label'] in m['admitted_labels']
                       and Path(m['queue_folder'],job['label']+'_attempt.json').is_file() for m in matches)
    base = live_resources()
    why, extra = available_to_start(base,base,[])
    if why:
        raise RuntimeError((why,extra))
    present = footprint(W34)
    remaining_group = sum(s == 'PENDING' for s in statuses)
    forecast = present['rounded_4KiB_bytes']+remaining_group*max(r['rounded_4KiB_bytes'] for r in budget['observed_static_chunks'])*1.25
    assert forecast+budget['formal_trajectory_planning_floor_bytes']+GIB <= 30*GIB
    write_new(EVIDENCE/f'{tag}_holdout_admission.json',dict(schema='B_G4_STAGGERED_BLIND_HOLDOUT_ADMISSION_V1',
        utc=utc(),preholdout_coefficient_lock=source(lock_path),model_full_hashes=lock['model_full_hashes'],
        frozen_coordinates=view['freeze_plan'],native_queue=source(view_path),queue_folder=str(CONTROL/tag),
        admitted_labels=[j['label'] for j,s in zip(jobs,statuses) if s == 'PENDING'],remaining_jobs=remaining_group,
        present_E=present,projected_static_complete_rounded_bytes=forecast,native_cores=1,physical_G4_release=False,G4_pass=False))
    if remaining_group:
        run(view_path,tag,list(GROUPS[1:]),workers=1,max_new=remaining_group)
        assert read(CONTROL/tag/'result.json')['stop_reason'] is None
    authority(lock_path,view_path)
    guard()


def audit_holdouts(view_path, lock_path, out):
    guard()
    lockref = source(lock_path)
    lock = authority(lock_path,view_path)
    view=read(view_path)
    held=read(view['freeze_plan']['path'])
    protocol=read(PROTOCOL)
    planned = {GROUPS[1]:{row_key(dict(p,tilt_deg=m)) for p in held['fresh_angle_holdouts_each_motor'] for m in MOTORS},
               GROUPS[2]:{row_key(dict(p,tilt_deg=m,temperature_C=80)) for p in held['fresh_T80_holdouts_each_motor'] for m in MOTORS}}
    assert [len(planned[role]) for role in GROUPS[1:]] == [192,90]
    trained = {row_key(p) for p in held['new_training']+held['reused_training']}
    assert all(set(p).isdisjoint(trained) for p in planned.values())
    assert planned[GROUPS[1]].isdisjoint(planned[GROUPS[2]])
    groups = defaultdict(list)
    bind = defaultdict(list)
    for p in EVIDENCE.glob('*_holdout_admission.json'):
        row = read(p)
        if row['preholdout_coefficient_lock'] == lockref:
            assert row['native_queue'] == source(view_path) and row['model_full_hashes'] == lock['model_full_hashes']
            for label in row['admitted_labels']:
                bind[label].append((p,Path(row['queue_folder'])/(label+'_attempt.json')))
    records = []
    seen = set()
    for job in view['jobs']:
        role,label = job['group'],job['label']
        if role not in GROUPS[1:]:
            continue
        state, artifacts = previous_attempt(job)
        assert state == 'COMPLETED'
        (admission,attempt), = [(p,a) for p,a in bind[label] if a.is_file()]
        occurrence = read(attempt)
        assert occurrence['label'] == label and occurrence['actual_exit_code'] == 0 and occurrence['audit']['passed']
        assert occurrence['native_sources'] == artifacts
        report = audit_completed_job(job)
        assert report['passed'] and report == occurrence['audit']
        profile = check_project(job)
        for r in report['rows']:
            key = row_key(r)
            assert key not in seen and key in planned[role]
            seen.add(key)
            groups[(role,r['tilt_deg'])].append(r)
        records.append(dict(label=label,admission=source(admission),attempt=source(attempt),
                            native_artifacts=artifacts,native_readback=profile,
                            raw_waveforms=[r['raw_waveform'] for r in report['rows']]))
    assert seen == set().union(*planned.values()) and len(records) == 36
    evaluations = {}
    for name,model in lock['models'].items():
        for role,count,rings in ((GROUPS[1],96,8),(GROUPS[2],45,0)):
            data = groups[role,int(name)]
            assert len(data) == count
            score = metrics(model,data,protocol,lock['training_scales_peak_Nm'][name])
            checks = fit_gate(score,protocol['fit_diagnostic_gates'],rings)
            evaluations[f'V{name}_{role}'] = dict(metrics=score,gates=checks,passed=all(checks.values()))
    assert source(lock_path) == lockref
    passed = all(v['passed'] for v in evaluations.values())
    write_new(out,dict(schema='B_G4_STAGGERED_MAP_VALIDATION_V1',utc=utc(),coefficient_lock=lockref,
        source=source(Path(__file__)),frozen_coordinates=view['freeze_plan'],verified_model_full_hashes=lock['model_full_hashes'],
        independent_angle_points=192,independent_80C_points=90,saved_one_core_projects=36,cases=records,scores=evaluations,
        static_map_pass=passed, independent_holdout_pass=passed, old_v3_failure_preserved=True,
        loss_model_accepted=False,physical_G4_release=False,G4_pass=False))
    print('G4_STATIC_HOLDOUT_RESULT',passed,out,flush=True)
    guard()
    if not passed:
        raise SystemExit('One or more independent static criteria failed; keep the frozen fit and observed holdouts.')


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    p.add_argument('stage',choices=('freeze','holdout-run','holdout-audit'))
    for name in ('view','training','qualification','out','lock','budget'):
        p.add_argument('--'+name,type=Path,required=name=='view')
    p.add_argument('--tag')
    a=p.parse_args()
    assert all(v is None or v.resolve().parent == EVIDENCE.resolve() for v in
               (a.view,a.training,a.qualification,a.out,a.lock,a.budget))
    if a.stage == 'freeze':
        freeze_training(a.view,a.training,a.qualification,a.out)
    elif a.stage == 'holdout-run':
        solve_holdouts(a.view,a.lock,a.budget,a.tag)
    else:
        audit_holdouts(a.view,a.lock,a.out)
