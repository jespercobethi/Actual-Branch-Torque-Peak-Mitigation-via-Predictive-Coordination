"""G2 tight-residual rotating study, separate projects/results, no G1 writes.

Only run after root's B control has finished and been independently assessed.
The original segmented/loose study is retained. Each new physical/discretization
point owns a separate project. Complete B is reused read-only at 125us/M2/20C.
"""
from g2_common import *
from g2_transient_post_agent_v2 import extract_checked
import math
import numpy as np
import shutil
import traceback
import re

TAG = 'agent_v4_tight'
FINAL = P2 / ('transient_study_' + TAG + '.json')
PARTIAL = P2 / ('transient_study_' + TAG + '_partial.json')
SOURCE = W2 / 'models/MotionAH20/MotionAH20.aedt'
CSV_ROOT = W2 / ('raw_' + TAG)
APP = None
REPORT = dict(utc=utc(), status='RUNNING', points=[], temperature_studies=[], projects=[])


def event(stage, **values):
    row = dict(utc=utc(), stage=stage, owner=TAG, **values)
    write(E2 / ('progress_' + TAG + '.json'), row)
    print(json.dumps(row, ensure_ascii=False), flush=True)


def checkpoint():
    REPORT['G1_unchanged'] = guard_G1()
    write(PARTIAL, REPORT)


def comparison(coarse, fine):
    values = {}
    for key in ['torque_average_Nm', 'mean_lambda_d_Wb', 'mean_lambda_q_Wb',
                'core_auxiliary_W', 'PM_resolved_eddy_W', 'copper_active_native_W']:
        floor = 1e-4 if key.endswith('_W') else (.001 if 'lambda' in key else 1.)
        values[key] = abs(coarse[key] - fine[key]) / max(abs(fine[key]), floor)
    return dict(relative_changes=values,
                passed=all(value <= (.05 if key.endswith('_W') else .02) for key, value in values.items()))


def anchor_check(row, temperature, current):
    """Same-angle anchor, not an invalid average-rotating/static comparison."""
    import csv
    with Path(row['waveform_csv']).open(encoding='utf-8-sig', newline='') as stream:
        records = list(csv.DictReader(stream))
    first = records[0]
    static = read(P2 / 'AH_static_study.json')['points']
    reference = next(p for p in static if p['temperature_C'] == temperature and p['mesh_level'] == min(row['spatial_level'], 3)
                     and p['point'] == ('Q80' if current else 'OC'))
    a = np.array([float(first['lambda_d_Wb']), float(first['lambda_q_Wb'])])
    b = np.array(reference['lambda_dq_Wb'])
    flux_error = float(np.linalg.norm(a - b) / np.linalg.norm(b))
    torque_difference = abs(float(first[row['torque_expression']]) - reference['torque_Nm'])
    torque_error = torque_difference / max(abs(reference['torque_Nm']), 1.)
    # Torque at an OC position is a tiny cogging value: no relative OC-torque claim.
    checks = dict(initial_flux_relative_error=flux_error, initial_loaded_torque_relative_error=torque_error,
                  flux_pass=flux_error <= .02, loaded_torque_pass=(torque_error <= .02 if current else True))
    assert checks['flux_pass'] and checks['loaded_torque_pass'], checks
    if temperature == 20 and current == 80:
        short = read(P2 / 'motion_preflight_v2.json')
        t = np.array([float(r['time_s']) for r in records])
        q = short['actual_torque_expression']
        native = np.array([float(r[row['torque_expression']]) for r in records])
        reference_t = np.array([r['time_s'] for r in short['traces'] if r['time_s'] >= .0005])
        reference_v = np.array([r[q] for r in short['traces'] if r['time_s'] >= .0005])
        delta = np.interp(reference_t, t, native) - reference_v
        relative = float(np.linalg.norm(delta) / np.linalg.norm(reference_v))
        checks.update(short_motion_5ms_loaded_torque_wave_relative_error=relative,
                      short_motion_crosscheck_pass=relative <= .05,
                      short_motion_scope='M1 short probe versus new mesh; same ideal80A/200rpm AH physical definition')
        assert checks['short_motion_crosscheck_pass'], checks
    return checks


def metadata(app, project, setup, name, temperature, current, dt_s, level, reused=False):
    frames = {n: app.modeler[n].part_coordinate_system for n in app.modeler.object_names if n.startswith('PM')}
    assert frames and all(v.startswith('G2_CS_') for v in frames.values())
    return dict(name=name, setup=setup, project=str(project), temperature_C=temperature,
                current_dq_A=current, dt_s=dt_s, spatial_level=level,
                steel_mm=REPORT['protocol']['spatial_levels'][level - 1][0],
                gap_mm=REPORT['protocol']['spatial_levels'][level - 1][1],
                symmetry_multiplier=app.symmetry_multiplier, PM_frames=frames,
                bindings={b.name: dict(b.props) for b in app.boundaries if b.name in ['PhaseA', 'PhaseB', 'PhaseC']},
                nonlinear_residual=1e-7, reuse_of_completed_B=reused,
                field_snapshots_saved=(temperature == 120 and current == 80 and level >= 3))


def run_point(name, temperature, current, dt_s, level):
    global APP
    folder = W2 / 'models' / (TAG + '_' + name)
    folder.mkdir(exist_ok=False)
    project = folder / (name + '.aedt')
    shutil.copyfile(SOURCE, project)
    APP = setup_aedt()(project=str(project), design='G2Sector', solution_type='TransientXY',
                       version='2024.2', non_graphical=True, new_desktop=True)
    app = APP
    for old in list(app.setup_names):
        assert app.delete_setup(old)
    assert app.symmetry_multiplier == 6
    definition = read(D2 / 'motor_definition_v2_AH.json')
    material = read(W2 / 'materials' / f'N38AH_{temperature}C.json')
    coils = [n for n in app.modeler.object_names if n.startswith('Coil')]
    magnets = [n for n in app.modeler.object_names if n.startswith('PM')]
    copper = app.materials.add_material(f'A4CuFill50_{temperature}C')
    copper.permeability = 1
    copper.conductivity = .5 * 58e6 / (1 + .00393 * (temperature - 20))
    copper.mass_density = .5 * 8960
    assert app.assign_material(coils, copper.name)
    for coil in coils:
        app.modeler[coil].solve_inside = True
    for name_pm in magnets:
        frame = app.modeler[name_pm].part_coordinate_system
        pm = app.materials.add_material(f'A4N38AH_{temperature}C_{name_pm}')
        pm.permeability = material['BH_points']
        pm.conductivity = definition['materials']['magnet']['conductivity_axial_S_m']
        pm.mass_density = definition['materials']['magnet']['density_kg_m3']
        assert pm.set_magnetic_coercivity(material['coercivity_magnitude_A_m'], 1, 0, 0)
        assert app.assign_material([name_pm], pm.name)
        app.modeler[name_pm].solve_inside = True
        app.modeler[name_pm].part_coordinate_system = frame
    assert app.eddy_effects_on(magnets, True)
    app['G2_Ipk'] = f'{current}A'
    for ph, shift in zip('ABC', ['', '-120deg', '+120deg']):
        winding = next(b for b in app.boundaries if b.name == 'Phase' + ph)
        winding.props['Type'] = 'Current'
        winding.props['IsSolid'] = False
        winding.props['Current'] = f'G2_Ipk*cos(2*pi*G2_fe*time+G2_thetaq{shift})'
        winding.props['Resistance'] = '0ohm'
        winding.props['Inductance'] = '0H'
        assert winding.update()
    meshes = {m.name: m for m in app.mesh.meshoperations}
    # Preserve the existing native false mapping flag; PyAEDT cannot roundtrip this operation type.
    steel, gap = REPORT['protocol']['spatial_levels'][level - 1]
    assert meshes['MotorLength'].update('MaxLength', f'{steel}mm')
    assert meshes['AirgapLength'].update('MaxLength', f'{gap}mm')
    setup = app.create_setup(name)
    setup.auto_update = False
    setup.props['NonlinearSolverResidual'] = '1e-7'
    setup.props['TimeIntegrationMethod'] = 'BackwardEuler'
    setup.props['TimeStep'] = f'{dt_s}s'
    setup.props['StopTime'] = '.2s'
    setup.props['OutputError'] = True
    setup.props['OutputPerObjectCoreLoss'] = True
    setup.props['OutputPerObjectSolidLoss'] = True
    save_fields = temperature == 120 and current == 80 and level >= 3
    setup.props['SaveFieldsType'] = 'Every N Steps' if save_fields else 'None'
    if save_fields:
        setup.props['N Steps'] = '50'
        setup.props['Steps From'] = '0s'
        setup.props['Steps To'] = '.2s'
    assert setup.update()
    setup.auto_update = True
    assert app.validate_simple() == 1
    app.save_project()
    native_config = project.read_text(encoding='utf-8', errors='replace')
    gap_block = re.search(r"\$begin 'CylindricalGap1'([\s\S]*?)\$end 'CylindricalGap1'", native_config)
    assert gap_block and 'UseBandMappingAngle=false' in gap_block.group(1), 'Native false mapping flag readback failed'
    for mesh_name, expected_mm in [('MotorLength', steel), ('AirgapLength', gap)]:
        mesh_block = re.search(r"\$begin '" + mesh_name + r"'([\s\S]*?)\$end '" + mesh_name + "'", native_config)
        assert mesh_block, ('Native mesh block missing', mesh_name)
        actual = re.search(r"MaxLength='([0-9.eE+-]+)mm'", mesh_block.group(1))
        assert actual and abs(float(actual.group(1)) - expected_mm) < 1e-10, ('Native MaxLength readback failed', mesh_name)
    event('POINT_START', name=name, T_C=temperature, I_A=current, dt_s=dt_s, level=level,
          stop_s=.2, residual=1e-7, project=str(project))
    start = time.monotonic()
    assert app.analyze_setup(name, cores=4, tasks=1, blocking=False)
    time.sleep(3)
    while app.desktop_class.are_there_simulations_running:
        elapsed = time.monotonic() - start
        if elapsed > 7200:
            app.desktop_class.stop_simulations(clean_stop=True)
            raise TimeoutError('Owned point exceeded predeclared7200s')
        event('POINT_SOLVING', name=name, elapsed_s=elapsed)
        time.sleep(15)
    row = extract_checked(app, name, temperature, current, .2, CSV_ROOT, logical_name=name)
    row.update(metadata(app, project, name, name, temperature, current, dt_s, level))
    row['solver_elapsed_s'] = time.monotonic() - start
    row['native_mapping_false_readback'] = True
    REPORT['points'].append(row)
    checkpoint()
    try:
        row['anchor_checks'] = anchor_check(row, temperature, current)
    except Exception as exc:
        row['anchor_check_failure'] = str(exc)
        checkpoint()
        raise
    assert row['periodicity_pass'], ('Periodicity1percent failed by0.2s', row['periodicity'])
    try:
        row['mesh_statistics'] = app.export_mesh_stats(name, output_file=str(folder / 'native_mesh_statistics.txt'))
        row['solver_profile'] = app.export_profile(name, output_file=str(folder / 'native_solver_profile.prof'))
    except Exception as exc:
        row['diagnostic_export_error'] = str(exc)
    app.save_project()
    app.release_desktop(close_projects=True, close_desktop=True)
    APP = None
    REPORT['projects'].append(dict(project=str(project), sha256=sha(project), T_C=temperature, setup=name))
    checkpoint()
    event('POINT_COMPLETE', name=name, torque_Nm=row['torque_average_Nm'], core_W=row['core_auxiliary_W'],
          PM_W=row['PM_resolved_eddy_W'], periodicity_pass=row['periodicity_pass'])
    return row


def reuse_B():
    global APP
    control = read(P2 / 'tight_residual_control.json')
    assert control['status'] == 'TIGHT_RESIDUAL_CONTROL_COMPLETE' and control['G1_unchanged']
    assert control['row']['periodicity_pass']
    project = Path(control['project'])
    assert not Path(str(project) + '.lock').exists(), 'Root B session must close before read-only reuse'
    digest = sha(project)
    APP = setup_aedt()(project=str(project), design='G2Sector', version='2024.2',
                       non_graphical=True, new_desktop=True)
    logical = 'A4_T20_Q80_Time_02'
    row = extract_checked(APP, 'Tight125us', 20, 80., .2, CSV_ROOT, logical_name=logical)
    row.update(metadata(APP, project, 'Tight125us', logical, 20, 80., .000125, 2, reused=True))
    REPORT['points'].append(row)
    row['anchor_checks'] = anchor_check(row, 20, 80.)
    APP.release_desktop(close_projects=True, close_desktop=True)
    APP = None
    assert sha(project) == digest, 'Read-only B project changed'
    for key in ['torque_average_Nm', 'core_auxiliary_W', 'PM_resolved_eddy_W', 'mean_lambda_d_Wb', 'mean_lambda_q_Wb']:
        assert abs(row[key] - control['row'][key]) <= max(1e-6, 1e-7 * abs(row[key])), key
    REPORT['projects'].append(dict(project=str(project), sha256=digest, T_C=20, setup='Tight125us', reused_B=True))
    checkpoint()
    event('COMPLETED_B_REUSED_READ_ONLY', name=logical, core_W=row['core_auxiliary_W'])
    return row


def main():
    assert guard_G1()
    assert not FINAL.exists() and not PARTIAL.exists()
    assert not CSV_ROOT.exists()
    assert read(P2 / 'AH_static_study.json')['all_mesh_and_L_gates_pass']
    assert read(P2 / 'AH_static_study.json')['all_temperature_holdouts_pass']
    protocol = dict(utc=utc(), before_new_outcomes=True, design_id=read(D2 / 'motor_definition_v2_AH.json')['design_id'],
                    owner=TAG, temperatures_C=[20, 120], current_dq_A=[0, 80], rpm=200, DC_bus_V=200,
                    nonlinear_solver_residual=1e-7, temporal_levels_s=[.00025, .000125, .0000625, .00003125],
                    spatial_levels=[[5, .5], [3, .33], [2, .2], [1.5, .133], [1, .1]],
                    minimum_two_temporal_levels=True, minimum_three_spatial_levels=True,
                    common_motion_band_segments_full_equivalent=1200, band_mapping_angle_enabled=False,
                    stop_s=.2, analysis_window_s=.1, repeatability_half_cycle_s=.05,
                    periodicity_relative_limit=.01, torque_flux_change_limit=.02, loss_change_limit=.05,
                    coreloss_is_auxiliary_not_in_field=True, independent_projects_per_point=True,
                    required_each_native_quantity_axis_complete=True, no_C_task_data=True,
                    source_project=str(SOURCE), source_project_sha256=sha(SOURCE),
                    old_loose_segmented_failures_retained=True,
                    scope='Finite conditional G2 numerical reference only; G3/G4 false; no G1/Mf backfill')
    REPORT['protocol'] = protocol
    write(D2 / ('transient_protocol_' + TAG + '.json'), protocol)
    CSV_ROOT.mkdir()
    b = reuse_B()
    for temperature in [20, 120]:
        temporal = []
        accepted_dt = None
        for index, delta in enumerate(protocol['temporal_levels_s'], 1):
            row = b if temperature == 20 and delta == .000125 else run_point(
                f'A4_T{temperature}_Q80_Time_{index:02d}', temperature, 80., delta, 2)
            temporal.append(row)
            assert row['active_copper_R_relative_error'] <= .05
            assert row['full_terminal_voltage_vector_peak_V'] <= 200 / math.sqrt(3)
            if len(temporal) >= 2:
                time_check = comparison(temporal[-2], temporal[-1])
                event('TIME_COMPARISON', T_C=temperature, comparisons=time_check)
                if time_check['passed']:
                    accepted_dt = delta
                    break
        assert accepted_dt is not None, 'Tight residual temporal refinement failed original gates'
        coarse = run_point(f'A4_T{temperature}_Q80_Space1', temperature, 80., accepted_dt, 1)
        spatial = [coarse, temporal[-1]]
        accepted_level = None
        for level in [3, 4, 5]:
            row = run_point(f'A4_T{temperature}_Q80_Space{level}', temperature, 80., accepted_dt, level)
            spatial.append(row)
            space_check = comparison(spatial[-2], spatial[-1])
            event('SPACE_COMPARISON', T_C=temperature, comparisons=space_check)
            if space_check['passed']:
                accepted_level = level
                break
        assert accepted_level is not None, 'Tight residual spatial refinement failed original gates'
        no_load = run_point(f'A4_T{temperature}_NoLoad', temperature, 0., accepted_dt, accepted_level)
        rated = spatial[-1]
        checks = dict(periodic=all(x['periodicity_pass'] for x in temporal + spatial + [no_load]),
                      temporal=time_check['passed'], spatial=space_check['passed'],
                      copper_R=rated['active_copper_R_relative_error'] <= .05,
                      voltage=rated['full_terminal_voltage_vector_peak_V'] <= 200 / math.sqrt(3),
                      mean_torque_flux=rated['mean_torque_flux_relative_error'] <= .05,
                      field_power_balance=rated['field_power_balance_relative_error'] <= .05,
                      no_load_emf=no_load['backEMF_vs_static_OC_flux_relative_error'] <= .05 and no_load['emf_vs_flux_derivative_relative_error'] <= .05,
                      initial_static_anchor=all(x['anchor_checks']['flux_pass'] and x['anchor_checks']['loaded_torque_pass'] for x in temporal + spatial + [no_load]),
                      individual_native_time_axes=all(x['native_axes_complete'] for x in temporal + spatial + [no_load]))
        REPORT['temperature_studies'].append(dict(T_C=temperature, accepted_dt_s=accepted_dt,
                  accepted_spatial_level=accepted_level, temporal_comparison=time_check, spatial_comparison=space_check,
                  rated_name=rated['name'], noload_name=no_load['name'], checks=checks, all_checks_pass=all(checks.values())))
        checkpoint()
        assert all(checks.values()), ('Temperature acceptance failed', checks)
        event('TEMPERATURE_NUMERICAL_GATES_COMPLETE', T_C=temperature, checks=checks)
    REPORT.update(status='ROTATING_STUDY_COMPLETE', all_original_numerical_gates_pass=True,
                  native_reopen_pending=True, dynamic_H_screen_pending=True, G2_final_pass=False)


if __name__ == '__main__':
    started = time.monotonic()
    try:
        main()
    except Exception as exc:
        REPORT.update(status='FAILED_OR_PARTIAL', error=str(exc), traceback=traceback.format_exc(),
                      all_original_numerical_gates_pass=False, G2_final_pass=False)
    finally:
        if APP:
            try:
                REPORT['vendor_messages'] = [str(x) for x in APP.odesktop.GetMessages('', '', 0)]
                APP.save_project()
            except Exception:
                pass
            APP.release_desktop(close_projects=True, close_desktop=True)
        REPORT.update(elapsed_s=time.monotonic() - started, G1_unchanged=guard_G1())
        if not FINAL.exists():
            write(FINAL, REPORT)
    if not REPORT.get('all_original_numerical_gates_pass'):
        raise SystemExit(1)
    write(P2 / 'current_transient_result.json', dict(utc=utc(), owner=TAG, path=str(FINAL),
          sha256=sha(FINAL), rotating_numerical_gates_complete=True, G2_final_pass=False,
          native_reopen_pending=True, dynamic_H_screen_pending=True))
    event('ROTATING_STUDY_COMPLETE_PENDING_NATIVE_H_QA', result=str(FINAL), G2_final_pass=False)
