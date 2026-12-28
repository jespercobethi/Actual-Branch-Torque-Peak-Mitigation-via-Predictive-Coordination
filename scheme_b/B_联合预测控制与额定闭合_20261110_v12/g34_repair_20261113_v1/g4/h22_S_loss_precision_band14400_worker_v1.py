"""Independent signed-speed field/loss case with complete original native axes (v1: band_sides=14400).

One new project per case. Static coenergy, PM eddy, aux core and mechanical
friction remain separate; no PWM, real cooling or real-machine claim.
"""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import sys
import time
import traceback
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT, W34, read, write, sha, guard, event, utc
from g4_sector_motion_builder_band14400_v1 import make_motion
from g4_signed_motion_wrap_v1 import validate_native_motion
HERE = Path(__file__).resolve().parent
APP = None


def postprocess(app, setup, folder, axis, rpm, Id, Iq, T, dt, stop):
    solution = setup + ' : Transient'
    required = ['Moving1.Position', 'Moving1.Torque', 'CoreLoss', 'SolidLoss', 'StrandedLoss',
                'CoreLoss(Stator)', 'CoreLoss(RotorSteel)', 'SolidLoss(PM0_R)', 'SolidLoss(PM1_L)']
    required += [f'{q}(Phase{ph})' for q in ['InputCurrent', 'FluxLinkage', 'InducedVoltage'] for ph in 'ABC']
    values = {}
    times = None
    axes = []
    expected = np.arange(round(stop / dt) + 1) * dt
    for q in required:
        data = app.post.get_solution_data(expressions=q, setup_sweep_name=solution, report_category='Transient',
                                          primary_sweep_variable='Time', domain='Sweep')
        assert data, ('Missing required native quantity', q)
        xx, yy = data.get_expression_data(q, convert_to_SI=True)
        xx = np.ravel(xx)
        yy = np.ravel(yy)
        assert len(xx) == len(yy) == len(expected) and np.all(np.isfinite(xx)) and np.all(np.isfinite(yy)), q
        assert np.max(abs(xx - expected)) < 1e-10, (q, xx[[0, -1]])
        if times is None:
            times = xx
        assert np.max(abs(xx - times)) < 1e-12, q
        axes.append(dict(quantity=q, count=len(xx), first_s=float(xx[0]), last_s=float(xx[-1]),
                         native_axis_sha256=hashlib.sha256(np.asarray(xx, dtype='<f8').tobytes()).hexdigest(),
                         native_values_sha256=hashlib.sha256(np.asarray(yy, dtype='<f8').tobytes()).hexdigest()))
        values[q] = yy
    omega = rpm * math.pi / 30
    position, motion_validation = validate_native_motion(values['Moving1.Position'], times, rpm)
    theta = 3 * position + math.atan2(axis[1], axis[0])

    def dq(abc):
        a = 2 / 3 * (abc[0] - .5 * abc[1] - .5 * abc[2])
        b = (abc[1] - abc[2]) / math.sqrt(3)
        return np.array([a * np.cos(theta) + b * np.sin(theta), -a * np.sin(theta) + b * np.cos(theta)])

    currents = np.array([values[f'InputCurrent(Phase{ph})'] for ph in 'ABC'])
    flux = np.array([values[f'FluxLinkage(Phase{ph})'] for ph in 'ABC'])
    idiq = dq(currents)
    ldlq = dq(flux)
    assert np.max(abs(idiq[0] - Id)) < 1e-3 and np.max(abs(idiq[1] - Iq)) < 1e-3
    induced = np.array([values[f'InducedVoltage(Phase{ph})'] for ph in 'ABC'])
    derivative = np.diff(flux, axis=1) / np.diff(times)
    mask = times >= stop * .5 - 1e-10
    positive = np.linalg.norm(induced[:, 1:][:, mask[1:]] - derivative[:, mask[1:]])
    negative = np.linalg.norm(-induced[:, 1:][:, mask[1:]] - derivative[:, mask[1:]])
    sign = 1 if positive <= negative else -1
    e = sign * induced

    def mean(v, start, end):
        m = (times >= start - 1e-10) & (times <= end + 1e-10)
        return float(np.trapezoid(v[m], times[m]) / (times[m][-1] - times[m][0]))

    summary = {}
    for key in ['Moving1.Torque', 'CoreLoss', 'CoreLoss(Stator)', 'CoreLoss(RotorSteel)', 'SolidLoss', 'StrandedLoss']:
        value = values[key]
        summary[key] = dict(mean=mean(value, stop * .5, stop), min=float(value[mask].min()), max=float(value[mask].max()))
    R20 = read(ROOT / 'g2_em_repair_20261113_v1/geometric_export_AH.json')['Rs_phase_20C_ohm']
    R = R20 * (1 + .00393 * (T - 20))
    terminal = e + R * currents
    terminaldq = dq(terminal)
    pin = mean(np.sum(e * currents, axis=0), stop * .5, stop)
    pm = summary['Moving1.Torque']['mean'] * omega
    peddy = summary['SolidLoss']['mean']
    balance = abs(pin - pm - peddy) / max(abs(pin), abs(pm), 1.)
    periodic = {}
    for key in ['Moving1.Torque', 'CoreLoss', 'SolidLoss', 'StrandedLoss']:
        a = mean(values[key], stop * .5, stop * .75)
        b = mean(values[key], stop * .75, stop)
        periodic[key] = abs(a - b) / max(abs(a), abs(b), 1. if key == 'Moving1.Torque' else 1e-4)
    values.update(id_A=idiq[0], iq_A=idiq[1], lambda_d_Wb=ldlq[0], lambda_q_Wb=ldlq[1],
                  conservative_flux_cross_torque_Nm=4.5 * (ldlq[0] * idiq[1] - ldlq[1] * idiq[0]))
    csvpath = folder / 'native_waveforms.csv'
    with csvpath.open('x', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['time_s', *values])
        writer.writerows(np.column_stack([times, *values.values()]))
    write(folder / 'native_quantity_axes.json', axes)
    return dict(temperature_C=T, rpm=rpm, id_A=Id, iq_A=Iq, phase_current_peak_A=math.hypot(Id, Iq),
                actual_Id_absmax_A=float(np.max(abs(idiq[0]))), actual_Iq_binding_error_A=float(np.max(abs(idiq[1] - Iq))),
                actual_dq_peak_A=float(np.linalg.norm(idiq, axis=0).max()), actual_phase_current_absmax_A=float(np.max(abs(currents))),
                native_axes_complete=True, axes=axes, quantities=summary, native_motion_validation=motion_validation,
                mean_lambda_dq_Wb=[mean(v, stop * .5, stop) for v in ldlq],
                mean_flux_cross_torque_Nm=mean(values['conservative_flux_cross_torque_Nm'], stop * .5, stop),
                field_induction_electrical_W=pin, field_mechanical_W=pm, PM_eddy_W=peddy,
                auxiliary_stator_core_W=summary['CoreLoss(Stator)']['mean'],
                auxiliary_rotor_core_W=summary['CoreLoss(RotorSteel)']['mean'],
                core_aux_not_feedback_to_field=True, MovingTorque_already_contains_PM_eddy_effect=True,
                PM_not_deducted_twice=True, existing_mechanical_b_not_added_again=True,
                phase_R_total_ohm=R, geometric_copper_total_W=1.5 * R * (Id**2 + Iq**2),
                ideal_terminal_voltage_vector_peak_V=float(np.linalg.norm(terminaldq[:, mask], axis=0).max()),
                induction_sign_to_dlambda=sign, field_power_balance_relative=balance,
                periodicity=periodic, periodicity_pass=all(v <= .01 for v in periodic.values()),
                waveform_csv=str(csvpath), waveform_sha256=sha(csvpath),
                evidence_scope='Ideal prescribed sinusoidal current; no PWM/drive tracking or real thermal identification')


def finite_saved_H(app, setup, folder, T, dt, stop):
    boundary = read(Path(f'E:/B_G2_em_20261113_v1/materials/N38AH_{T}C.json'))['linearity_boundary_1percent_Br_H_A_m']
    variables = app.available_variations.nominal_variation(dependent_params=False)
    flat = []
    for key, value in variables.items():
        if app.variable_manager.variables[key].sweep:
            flat.extend([key + ':=', value])
    begin = round((stop * .5) / dt)
    end = round(stop / dt)
    indices = list(range(begin, end + 1, 25))
    rows = []
    f = app.ofieldsreporter
    for index in indices:
        timestamp = index * dt
        for pm in [n for n in app.modeler.object_names if n.startswith('PM')]:
            path = folder / (pm + f'_Hnorm_{index:05d}.fld')
            f.CalcStack('clear')
            f.EnterQty('H')
            f.CalcOp('Mag')
            f.EnterSurf(pm)
            f.CalcOp('Maximum')
            f.CalculatorWrite(str(path), ['Solution:=', setup + ' : Transient'], [*flat, 'Time:=', f'{timestamp:.16g}s'])
            assert path.is_file()
            value = float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())
            assert np.isfinite(value) and value >= 0
            rows.append(dict(object=pm, time_s=timestamp, max_H_norm_A_m=value, Hparallel_lower_bound_A_m=-value,
                             recoil_linearity_boundary_A_m=boundary, sufficient_margin_A_m=-value - boundary,
                             sufficient_pass=bool(-value >= boundary), field_file=str(path), sha256=sha(path)))
    f.CalcStack('clear')
    return dict(rows=rows, all_pass=all(r['sufficient_pass'] for r in rows),
                scope='Finite savedtime snapshots and native FEM extrema only; sufficient norm failure is inconclusive, not demagnetization proof')


def main(job, report):
    global APP
    guard()
    label = job['label']
    assert label.replace('_', '').isalnum()
    assert job.get('band_sides', 14400) == 14400
    point = job['points'][0]
    T = job['temperature_C']
    rpm = point['rpm']
    Id = point['id_A']
    Iq = point['iq_A']
    assert 10 <= abs(rpm) <= 500 and abs(Id) <= 2 and abs(Iq) <= 82
    choice = read(ROOT / 'reports/g34_repair_20261113_v1/g4_candidate_selection_after24_v2.json')
    assert job['tilt_deg'] in [20, choice['selected_tilt_deg']]
    plan = read(HERE / 'g4_independent_candidate_protocol_v3.json')
    motor = next(m for m in plan['motors'] if m['tilt_deg'] == job['tilt_deg'])
    axis = read(ROOT / 'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    folder = W34 / 'g4/h22_fullsuite_20261119ag/models' / label
    folder.mkdir(parents=True, exist_ok=False)
    project = folder / (label + '.aedt')

    def stage(name, **kwargs):
        report.update(stage=name, heartbeat=report.get('heartbeat', 0) + 1)
        write(folder / 'worker_progress.json', report)
        event(label, name, **kwargs)

    report.update(job=job, project=str(project), points=[])
    stage('BUILD_START')
    APP, geometry, receipt = make_motion(project, motor['config'], T, axis)
    APP['G4_Phi'] = f'{math.atan2(axis[1], axis[0]):.17g}rad'
    APP['G4_Id'] = f'{Id}A'
    APP['G4_Iq'] = f'{Iq}A'
    APP['G4_fe'] = f'{3 * rpm / 60}Hz'
    motion = next(b for b in APP.boundaries if 'Angular Velocity' in b.props)
    motion.props['Angular Velocity'] = f'{rpm}rpm'
    motion.props['InitPos'] = '0deg'
    assert motion.update()
    for ph, shift in zip('ABC', ['', '-120deg', '+120deg']):
        b = next(b for b in APP.boundaries if b.name == 'Phase' + ph)
        theta = f'(G4_Phi+2*pi*G4_fe*time{shift})'
        b.props['Current'] = f'G4_Id*cos({theta})-G4_Iq*sin({theta})'
        assert b.update()
    mesh = {m.name: m for m in APP.mesh.meshoperations}
    assert mesh['MotorLength'].update('MaxLength', f"{job['steel_mm']}mm")
    assert mesh['AirgapLength'].update('MaxLength', f"{job['gap_mm']}mm")
    dt = job['dt_s']
    stop = .08 * 500 / abs(rpm)
    assert round(stop / dt) in (800, 1600, 3200)
    setup = APP.create_setup('G4Signed500')
    setup.auto_update = False
    setup.props['NonlinearSolverResidual'] = '1e-7'
    setup.props['TimeIntegrationMethod'] = 'BackwardEuler'
    setup.props['TimeStep'] = f'{dt}s'
    setup.props['StopTime'] = f'{stop}s'
    setup.props['OutputError'] = True
    setup.props['OutputPerObjectCoreLoss'] = True
    setup.props['OutputPerObjectSolidLoss'] = True
    setup.props['SaveFieldsType'] = 'Every N Steps'
    setup.props['N Steps'] = '25'
    setup.props['Steps From'] = '0s'
    setup.props['Steps To'] = f'{stop}s'
    assert setup.update()
    setup.auto_update = True
    assert APP.validate_simple() == 1
    APP.save_project()
    stage('BEFORE_NATIVE_ANALYZE')
    started = time.monotonic()
    assert APP.analyze_setup('G4Signed500', cores=1, tasks=1, blocking=False)
    time.sleep(2)
    last_growth = started
    previous_size = -1
    while APP.desktop_class.are_there_simulations_running:
        size = sum(f.stat().st_size for f in project.with_suffix('.aedtresults').rglob('*.profile'))
        now = time.monotonic()
        if size > previous_size:
            last_growth = now
            previous_size = size
        if now - last_growth > 900:
            APP.desktop_class.stop_simulations(clean_stop=True)
            raise TimeoutError('No growth in owned native solver profile for 900 seconds')
        stage('NATIVE_SOLVING', elapsed_s=now - started, native_profile_bytes=size)
        time.sleep(10)
    stage('EXPORT_NATIVE_AXES')
    row = postprocess(APP, 'G4Signed500', folder, axis, rpm, Id, Iq, T, dt, stop)
    stage('PM_H_SAVED_SNAPSHOTS')
    row['saved_snapshot_H_sufficient_bound'] = finite_saved_H(APP, 'G4Signed500', folder, T, dt, stop)
    row.update(tilt_deg=job['tilt_deg'], native_project=str(project), dt_s=dt, stop_s=stop,
               mesh=dict(steel_mm=job['steel_mm'], gap_mm=job['gap_mm']),
               moving_band_segments_full_equivalent=receipt['moving_band_segments_full_equivalent'],
               native_solve_elapsed_s=time.monotonic() - started)
    report['points'] = [row]
    stage('SAVE_PROJECT')
    APP.save_project()
    stage('CLOSE_DESKTOP')
    APP.release_desktop(close_projects=True, close_desktop=True)
    APP = None
    report.update(status='COMPLETE_SIGNED500_FINITE_LOSS_CASE', project_sha256=sha(project), G4_pass=False)
    write(folder / 'worker_result.json', report)
    guard()


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--job', required=True)
    a = p.parse_args()
    job = read(a.job)
    report = dict(utc=utc(), status='RUNNING', points=[], G4_pass=False)
    try:
        main(job, report)
    except BaseException as exc:
        report.update(status='FAILED_OR_PARTIAL_LOSS_CASE', error=str(exc), traceback=traceback.format_exc())
        if APP:
            try:
                APP.save_project()
            except Exception:
                pass
            APP.release_desktop(close_projects=True, close_desktop=True)
        folder = W34 / 'g4/h22_fullsuite_20261119ag/models' / job['label']
        if folder.exists():
            write(folder / 'worker_result.json', report)
    if report['status'] != 'COMPLETE_SIGNED500_FINITE_LOSS_CASE':
        raise SystemExit(1)
