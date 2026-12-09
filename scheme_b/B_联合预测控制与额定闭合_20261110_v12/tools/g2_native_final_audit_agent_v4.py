"""Read-only native reopen + finite saved-field sufficient H bound + CSV audit.

No electromagnetic solve is launched by this script. Solver projects are opened
and closed without saving. All new postprocessing artifacts remain on D:/E:.
The H bound is deliberately sufficient, not a physical demagnetization verdict.
"""
from g2_common import *
from g2_transient_post_agent_v2 import extract_checked
from g2_finalize_export_agent import audit_transient
import math
import numpy as np
import traceback

TAG = 'agent_v4_tight'
RAW = W2 / ('native_final_audit_' + TAG)
NATIVE_REPORT = P2 / ('native_reopen_audit_' + TAG + '.json')
H_REPORT = P2 / ('dynamic_H_screen_' + TAG + '.json')
CSV_REPORT = P2 / ('independent_csv_audit_' + TAG + '.json')
FINAL_REPORT = P2 / ('G2_numerical_gate_audit_' + TAG + '.json')
APP = None


def event(stage, **values):
    row = dict(utc=utc(), stage=stage, owner=TAG, **values)
    write(E2 / ('progress_native_audit_' + TAG + '.json'), row)
    print(json.dumps(row, ensure_ascii=False), flush=True)


def stable_close(app, project, expected):
    app.release_desktop(close_projects=True, close_desktop=True)
    assert sha(project) == expected, 'Native project changed during read-only audit'


def native_reopen(study):
    global APP
    report = dict(utc=utc(), status='RUNNING', checks=[], all_pass=False)
    by_name = {row['name']: row for row in study['points']}
    assert len(by_name) == len(study['points']), 'One immutable CSV per final point required'
    for original in by_name.values():
        project = Path(original['project'])
        original_sha = sha(project)
        assert not Path(str(project) + '.lock').exists()
        APP = setup_aedt()(project=str(project), design='G2Sector', version='2024.2',
                           non_graphical=True, new_desktop=True)
        reloaded = extract_checked(APP, original['setup'], original['temperature_C'],
                                   original['current_dq_A'], original['stop_s'], RAW / 'waveforms',
                                   logical_name=original['name'] + '_native_reopen')
        keys = ['torque_average_Nm', 'torque_min_Nm', 'torque_max_Nm', 'mean_lambda_d_Wb',
                'mean_lambda_q_Wb', 'core_auxiliary_W', 'PM_resolved_eddy_W', 'copper_active_native_W',
                'full_terminal_voltage_vector_peak_V', 'field_electrical_power_W',
                'field_mechanical_power_W', 'field_power_balance_relative_error',
                'phase_backEMF_fundamental_peak_V', 'phase_flux_fundamental_Wb']
        differences = {key: abs(original[key] - reloaded[key]) for key in keys}
        assert all(differences[key] <= max(1e-6, abs(original[key]) * 1e-7) for key in keys), differences
        assert reloaded['periodicity_pass'] == original['periodicity_pass'] is True
        assert reloaded['native_axes_complete'] and reloaded['original_time_axes_all_identical']
        source_snapshot = dict(project=str(project), setup=original['setup'], logical_name=original['name'],
                               project_sha256=original_sha, native_axes=reloaded['quantity_axis_checks'],
                               independent_native_time_axis_coverage=True,
                               native_source_matches_exported_csv=True, scalar_absolute_differences=differences,
                               reopened_waveform=reloaded['waveform_csv'],
                               reopened_waveform_sha256=reloaded['waveform_sha256'])
        stable_close(APP, project, original_sha)
        APP = None
        source_snapshot['source_project_unchanged'] = True
        report['checks'].append(source_snapshot)
        write(NATIVE_REPORT.with_name(NATIVE_REPORT.stem + '_partial.json'), report)
        assert guard_G1()
        event('NATIVE_REOPEN_POINT_PASS', name=original['name'], quantities=len(reloaded['quantity_axis_checks']))
    report.update(status='PASS_NATIVE_REOPEN_ALL_REQUIRED_ORIGINAL_AXES_AND_VALUES', all_pass=True,
                   each_required_native_axis_complete=True, no_interpolation_hides_truncated_axis=True,
                   G1_unchanged=guard_G1())
    write(NATIVE_REPORT, report)
    return report


def dynamic_H_bound(study):
    global APP
    hot = next(s for s in study['temperature_studies'] if s['T_C'] == 120)
    row = next(p for p in study['points'] if p['name'] == hot['rated_name'])
    assert row['field_snapshots_saved']
    project = Path(row['project'])
    digest_before = sha(project)
    boundary = read(W2 / 'materials/N38AH_120C.json')['linearity_boundary_1percent_Br_H_A_m']
    assert boundary == -1525000.
    dt_s, stop = row['dt_s'], row['stop_s']
    begin_index = round((stop - .1) / dt_s)
    end_index = round(stop / dt_s)
    assert begin_index % 50 == 0 and end_index % 50 == 0
    times = [index * dt_s for index in range(begin_index, end_index + 1, 50)]
    assert times[0] >= stop - .1 - 1e-9 and times[-1] <= stop + 1e-9
    folder = RAW / 'H_sufficient_bound'
    folder.mkdir(parents=True, exist_ok=False)
    report = dict(utc=utc(), status='RUNNING', all_pass=False, rows=[],
                   project=str(project), setup=row['setup'], temperature_C=120,
                   linearity_boundary_H_A_m=boundary, saved_snapshot_times_s=times,
                   equation='H_parallel = H dot unit_m >= -|H| >= -max_PM|H|',
                   criterion='-max_PM|H| >= unchanged120C1percent-recoil-linearity boundary',
                   physical_scope='Finite saved-time snapshots and native FEM spatial extrema only; no continuous-time or real-batch guarantee',
                   failure_scope='Failure of a sufficient norm bound is inconclusive; it is not a demagnetization finding')
    APP = setup_aedt()(project=str(project), design='G2Sector', version='2024.2',
                       non_graphical=True, new_desktop=True)
    fields = APP.ofieldsreporter
    variables = APP.available_variations.nominal_variation(dependent_params=False)
    variation = []
    for key, value in variables.items():
        if APP.variable_manager.variables[key].sweep:
            variation.extend([key + ':=', value])
    magnets = [name for name in APP.modeler.object_names if name.startswith('PM')]
    assert set(magnets) == {'PM0_R', 'PM1_L'}
    for time_s in times:
        for magnet in magnets:
            path = folder / (f'{magnet}_time_{round(time_s * 1000000):09d}us_maxHnorm.fld')
            fields.CalcStack('clear')
            fields.EnterQty('H')
            fields.CalcOp('Mag')
            fields.EnterSurf(magnet)
            fields.CalcOp('Maximum')
            fields.CalculatorWrite(str(path), ['Solution:=', row['setup'] + ' : Transient'],
                                   [*variation, 'Time:=', f'{time_s:.16g}s'])
            assert path.is_file(), 'Missing native saved H field export'
            norm = float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())
            assert np.isfinite(norm) and norm > 0, 'Zero/empty native PM field is not a valid sufficient-bound measurement'
            margin = -norm - boundary
            report['rows'].append(dict(object=magnet, time_s=float(time_s),
                    mechanical_angle_deg=float(200 * 6 * time_s), max_H_norm_A_m=norm,
                    H_parallel_rigorous_lower_bound_A_m=-norm, sufficient_linearity_margin_A_m=margin,
                    sufficient_bound_pass=bool(margin >= 0), native_field_file=str(path), sha256=sha(path)))
        write(H_REPORT.with_name(H_REPORT.stem + '_partial.json'), report)
        event('DYNAMIC_H_FINITE_SNAPSHOT', time_s=float(time_s),
              minimum_sufficient_margin_A_m=min(x['sufficient_linearity_margin_A_m'] for x in report['rows']))
    fields.CalcStack('clear')
    stable_close(APP, project, digest_before)
    APP = None
    passed = all(row['sufficient_bound_pass'] for row in report['rows'])
    report.update(status=('PASS_FINITE_SAVED_SNAPSHOT_HPARALLEL_SUFFICIENT_BOUND' if passed else
                          'SUFFICIENT_BOUND_NOT_MET_DIRECT_BODY_PROJECTION_REQUIRED'), all_pass=passed,
                   source_project_unchanged=True, minimum_sufficient_margin_A_m=min(x['sufficient_linearity_margin_A_m'] for x in report['rows']),
                   G1_unchanged=guard_G1())
    write(H_REPORT, report)
    return report


def main():
    assert guard_G1()
    for path in [NATIVE_REPORT, H_REPORT, CSV_REPORT, FINAL_REPORT]:
        assert not path.exists(), 'Never overwrite old audit evidence'
    assert not RAW.exists()
    RAW.mkdir()
    pointer = read(P2 / 'current_transient_result.json')
    study_file = Path(pointer['path'])
    assert study_file.is_relative_to(P2) and sha(study_file) == pointer['sha256']
    study = read(study_file)
    assert study['status'] == 'ROTATING_STUDY_COMPLETE' and study['all_original_numerical_gates_pass']
    assert len(study['temperature_studies']) == 2 and all(s['all_checks_pass'] for s in study['temperature_studies'])
    # Recalculate directly from raw phase quantities before any final positive audit.
    csv_audit = audit_transient(study, read(D2 / 'motor_definition_v2_AH.json'),
                                read(D2 / 'geometric_export_AH.json'), read(P2 / 'AH_static_study.json'))
    write(CSV_REPORT, csv_audit)
    native = native_reopen(study)
    H = dynamic_H_bound(study)
    all_pass = bool(csv_audit['all_independent_csv_checks_pass'] and native['all_pass'] and H['all_pass'])
    report = dict(utc=utc(), status=('G2_NUMERICAL_EVIDENCE_GATES_COMPLETE_ROOT_FINAL_REVIEW_PENDING' if all_pass else
                                   'G2_NUMERICAL_FINAL_AUDIT_INCOMPLETE'), all_pass=all_pass,
                  G2_numerical_evidence_gates_pass=all_pass, G2_final_pass=False,
                  G3_real_thermal_rating_pass=False, G4_joint_control_design_pass=False,
                  transient_result=str(study_file), transient_sha256=sha(study_file),
                  native_reopen_report=str(NATIVE_REPORT), native_reopen_sha256=sha(NATIVE_REPORT),
                  dynamic_H_report=str(H_REPORT), dynamic_H_sha256=sha(H_REPORT),
                  independent_csv_report=str(CSV_REPORT), independent_csv_sha256=sha(CSV_REPORT),
                  G1_unchanged=guard_G1())
    write(FINAL_REPORT, report)
    pointer.update(native_reopen_audit=str(NATIVE_REPORT), dynamic_H_screen=str(H_REPORT),
                   independent_csv_audit=str(CSV_REPORT), numerical_gate_audit=str(FINAL_REPORT),
                   native_reopen_pending=False, dynamic_H_screen_pending=not H['all_pass'],
                   G2_numerical_evidence_gates_pass=all_pass, G2_final_pass=False)
    write(P2 / 'current_transient_result.json', pointer)
    assert all_pass, 'No overall numerical pass; inspect retained final audit evidence'
    event('NATIVE_H_AND_INDEPENDENT_CSV_AUDITS_COMPLETE', result=str(FINAL_REPORT), G2_final_pass=False)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        failure = dict(utc=utc(), status='FAILED_OR_PARTIAL', error=str(exc), traceback=traceback.format_exc(),
                       G2_final_pass=False, G1_unchanged=guard_G1())
        if APP:
            try:
                APP.release_desktop(close_projects=True, close_desktop=True)
            except Exception as cleanup_error:
                failure['owned_session_cleanup_error'] = str(cleanup_error)
        path = P2 / ('native_final_audit_' + TAG + '_failure.json')
        if not path.exists():
            write(path, failure)
        print(json.dumps(failure, ensure_ascii=False), flush=True)
        raise SystemExit(1)
