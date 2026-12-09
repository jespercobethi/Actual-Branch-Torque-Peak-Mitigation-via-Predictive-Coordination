"""Independent-resource thermal screen with explicitly finite native loss sources."""
import argparse
import os

os.environ['OPENBLAS_NUM_THREADS'] = '2'
os.environ['OMP_NUM_THREADS'] = '2'

import numpy as np
from scipy.integrate import solve_ivp
from scipy.sparse import diags

import g3_thermal_model_v2 as thermal
from g3_envelopes import orbit, symmetric
from g34_common import D34, R34, W34, Path, guard, read, sha, utc


def evidence(path):
    return dict(path=str(path), sha256=sha(path))


def case_heat(case, original_stator, original_rotor_pm, padding):
    if not case['finite_case_numeric_pass'] or not case['native_axis_value_hashes_exact']:
        raise ValueError('Source case is not a verified finite native trace')
    for key in ('raw_waveform', 'native_axes', 'native_project', 'worker_result', 'watchdog_result'):
        file = case[key]
        if not Path(file['path']).resolve().is_relative_to(W34.resolve()) or sha(file['path']) != file['sha256']:
            raise ValueError(f"{case['label']} source integrity: {key}")
    samples = case['samples']
    core = samples['stator_core_W']['maximum']
    rotor_core = samples['rotor_core_W']['maximum']
    magnet = samples['PM_eddy_W']['maximum']
    if min(core, rotor_core, magnet) < 0:
        raise ValueError('Negative source power')
    return max(core * padding, original_stator), max((rotor_core + magnet) * padding, original_rotor_pm)


def local_resistance_crosscheck(matrix, capacities, copper_at20, noncopper, limit, ambient, hot, on):
    inverse = diags(1/capacities)
    feedback = thermal.ALPHA*copper_at20
    operator = inverse @ (diags(feedback) - matrix)
    load = (copper_at20*(1+thermal.ALPHA*(ambient-20)) + noncopper)/capacities
    original_operator = -inverse @ matrix
    capped_load = (copper_at20*(1+thermal.ALPHA*(limit-20)) + noncopper)/capacities
    sample_time = np.linspace(0, on, 61)
    start = np.full(len(capacities), hot-ambient)

    def simulate(op, forcing):
        result = solve_ivp(lambda time, rise: op @ rise + forcing, (0, on), start, method='BDF',
                           jac=op, t_eval=sample_time, rtol=1e-8, atol=1e-9)
        if not result.success or result.y.shape[1] != len(sample_time):
            raise RuntimeError(result.message)
        return result.y

    actual = simulate(operator, load)
    capped = simulate(original_operator, capped_load)
    return dict(hot_start_6s_local_R_T_sample_max_C=float(ambient+actual.max()),
                hot_start_6s_capped_R120_sample_max_C=float(ambient+capped.max()),
                local_R_T_minus_capped_max_C=float(np.max(actual-capped)),
                comparison_pass=bool(np.max(actual-capped) < 1e-6))


def main(tag, audit_path):
    guard()
    protocol_path = D34/'g3_g4_resource_overlay_protocol_v1.json'
    protocol = read(protocol_path)
    phase_current = protocol['phase_current_or_dq_coverage_A']
    resistance_ratio = protocol['actual_R20_ratio_max']
    cooling = protocol['worst_cooling_multiplier']
    noncu_scale = protocol['noncu_multiplier']
    limit, ambient = protocol['temperature_limit_C'], protocol['ambient_C']
    hot = max(protocol['uniform_initial_temperature_C'])
    on, off = protocol['named_cycle_on_s'], protocol['named_cycle_rest_s']
    assert (on, off, ambient, hot, limit) == (6., 54., 40., 100., 120.)
    report = R34/f'{tag}.json'
    if report.exists():
        raise FileExistsError(report)
    audit_path = Path(audit_path)
    audit = read(audit_path)
    if audit['schema'] != 'B_G4_NATIVE_SIGNED_LOSS_READONLY_AUDIT_V3':
        raise ValueError('Wrong loss audit schema')
    geom_path = D34/'g4/g4_independent_candidate_protocol_v2.json'
    selection_path = R34/'g4_candidate_selection_after24_v2.json'
    selection = read(selection_path)
    tilts = (20, selection['selected_tilt_deg'])
    previous = R34/'g3_thermal_v1.json'
    stator200, rotor200, _ = read(previous)['noncu_sampled_source_envelope_W']
    motors = []
    for tilt in tilts:
        cases = [case for case in audit['cases'] if case['tilt_deg'] == tilt]
        if not cases:
            raise ValueError(f'Missing motor V{tilt} native evidence')
        capped = np.max([case_heat(case, stator200 if tilt == 20 else 0.,
                                   rotor200 if tilt == 20 else 0., 1.05) for case in cases], axis=0)
        mechanical_source = protocol['mechanical_source_model_envelope_W']
        assert mechanical_source >= protocol['maximum_b_omega2_W']
        loss = np.r_[capped*noncu_scale, mechanical_source]
        outputs = []
        for spacing in (0.0006, 0.0003):
            network = thermal.Network(spacing, cooling)
            copper20 = network.copper(np.full(3, phase_current)) * resistance_ratio
            compare = np.zeros(network.N)
            compare[-3:] = loss
            matrix, capacities, copper20_small = symmetric(network, copper20)
            _, _, noncopper_small = symmetric(network, compare)
            conductance_rows = np.asarray(matrix.sum(axis=1)).ravel()
            offdiag = matrix - diags(matrix.diagonal())
            if not ((capacities > 0).all() and conductance_rows.min() >= -1e-10 and offdiag.data.max() <= 0):
                raise ValueError('Thermal positivity premise failed')
            source = copper20_small*(1+thermal.ALPHA*(limit-20)) + noncopper_small
            coarse = orbit(matrix, capacities, source, 1.)
            fine = orbit(matrix, capacities, source, .5)
            bdf = local_resistance_crosscheck(matrix, capacities, copper20_small, noncopper_small,
                                             limit, ambient, hot, on)
            outputs.append(dict(spacing_m=spacing, thermal_nodes=matrix.shape[0], copper_R120_total_W=float(
                copper20_small.sum()*(1+thermal.ALPHA*(limit-20))), external_ON_W=loss.tolist(),
                cold_6_on_54_off_bound_C=fine['certified_discrete_spatial_periodic_upper_C'],
                hot_6_on_54_off_bound_C=fine['uniform100C_start_all_cycles_upper_C'],
                time_upper_bound_change_C=abs(fine['uniform100C_start_all_cycles_upper_C']-
                                              coarse['uniform100C_start_all_cycles_upper_C']),
                time_check=fine, warm_single_ON_crosscheck=bdf))
        spatial_delta = abs(outputs[0]['hot_6_on_54_off_bound_C']-outputs[1]['hot_6_on_54_off_bound_C'])
        max_temp = max(row['hot_6_on_54_off_bound_C'] for row in outputs)
        numerical = (spatial_delta <= 1. and all(row['time_upper_bound_change_C'] <= 1. and
                     row['time_check']['BE_vs_exact_max_difference_C'] <= 1. and
                     row['warm_single_ON_crosscheck']['comparison_pass'] for row in outputs))
        motors.append(dict(tilt_deg=tilt, native_conditions=[dict(label=case['label'], rpm=case['rpm'],
                            id_A=case['id_A'], iq_A=case['iq_A'], T_C=case['temperature_C'],
                            dt_s=case['time_step_s'], mesh=case['mesh']) for case in cases],
                          simulated_external_sources_W=dict(stator=loss[0], rotor_and_magnet=loss[1], housing=loss[2]),
                          rows=outputs, grid_change_C=spatial_delta, hottest_discrete_bound_C=max_temp,
                          limit_margin_C=limit-max_temp, numerical_checks_pass=numerical,
                          specified_source_pass=numerical and max_temp < limit))
        print(f'G3_G4_SAMPLE_SOURCE_V{tilt} HOT_BOUND {max_temp:.6f} C MARGIN {limit-max_temp:.6f} C',flush=True)
    guard()
    with report.open('x', encoding='utf-8', newline='\n') as stream:
        import json
        json.dump(dict(schema='B_G3_G4_THERMAL_FINITE_SOURCE_SCREEN_V1', utc=utc(),
                       source_audit=evidence(audit_path), protocol=evidence(protocol_path),
                       shared_geometry_protocol=evidence(geom_path), selected_geometry=evidence(selection_path),
                       retained_original_G3=evidence(previous), thermal_model=evidence(thermal.__file__),
                       phase_current_envelope_A=phase_current, resistance_ratio=resistance_ratio,
                       ambient_C=ambient, hot_start_C=hot, limit_C=limit, cooling_multiplier=cooling,
                       on_s=on, off_zero_loss_s=off, source_maximum_padding=1.05, noncu_scale=noncu_scale,
                       motor_results=motors, all_sampled_source_screens_pass=all(row['specified_source_pass'] for row in motors),
                       temperature_bound_scope='Discrete network with all-phase |I|<=83 A, local R20*1.1, sampled pointwise maxima as specified sources, 6 s ON/54 s zero-loss REST. Not a continuous-current rating.',
                       native_loss_source_is_full_domain_bound=False, complete_G4_thermal_release=False,
                       real_thermal_rating_pass=False, G4_pass=False), stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--tag', required=True)
    parser.add_argument('--loss-audit', required=True)
    options = parser.parse_args()
    if not options.tag.isascii() or not options.tag.replace('_', '').isalnum():
        raise ValueError('Invalid tag')
    main(options.tag, options.loss_audit)
