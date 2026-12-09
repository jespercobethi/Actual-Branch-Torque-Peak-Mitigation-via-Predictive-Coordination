"""Bound extra standby loss over all cycles without changing the frozen duty screen."""
import argparse
import json
import os
from pathlib import Path

os.environ['OPENBLAS_NUM_THREADS'] = '1'
os.environ['OMP_NUM_THREADS'] = '1'

import numpy as np
from scipy.sparse.linalg import spsolve

from g34_common import R34, guard, read, sha, utc
import g3_thermal_model_v2 as thermal
from g3_envelopes import orbit, symmetric

RESERVE_C = 1.
EXTRA_EXT_W = np.array([10., 10., 10.])  # stator, rotor+PM, housing worst placement by node
WITNESS_REST_A = 20.


def src(path):
    return dict(path=str(Path(path).resolve()), sha256=sha(path))


def grid(row, loss, baseline):
    spacing=row['spacing_m']; cooling=baseline['cooling_multiplier']; limit=baseline['limit_C']
    r_ratio=baseline['resistance_ratio']; r_ratio *= 1+thermal.ALPHA*(limit-20)
    net=thermal.Network(spacing, cooling)
    coil_a2=net.copper(np.ones(3))*r_ratio
    on=coil_a2*(baseline['phase_current_envelope_A']**2); on[-3:]+=loss
    K,C,load=symmetric(net,on)
    old=orbit(K,C,load,.5)
    old_limit=old['uniform100C_start_all_cycles_upper_C']
    assert abs(old_limit-row['hot_6_on_54_off_bound_C'])<1e-7
    unit_sources = [coil_a2] + [np.eye(1, net.N, node).ravel() for node in range(net.n,net.N)]
    upper=np.column_stack([symmetric(net,q)[2] for q in unit_sources])
    gain=spsolve(K, upper)
    assert np.min(gain) >= 0 and np.max(np.abs(K@gain-upper))<1e-7
    rejection=24 * cooling * gain[-1]
    assert np.max(np.abs(rejection-upper.sum(axis=0)))<1e-7
    external = gain[:,1:] @ EXTRA_EXT_W
    a2_limit=float(np.min((limit - RESERVE_C - old_limit - external)/gain[:,0]))
    q=[WITNESS_REST_A**2, *EXTRA_EXT_W]
    increment=float(np.max(gain @ q))
    rest_test_bound=old_limit+increment
    return dict(spacing_m=spacing,nodes=K.shape[0],reproduced_zero_rest_hot_bound_C=old_limit,
        extra_source_power_W=dict(copper_capped_W=float(q[0]*upper[:,0].sum()),
                                  stator_W=q[1],rotor_and_PM_W=q[2],housing_W=q[3]),
        max_temperature_gain_per_source=[float(val) for val in gain.max(axis=0)],
        nonnegative_gain=True, conduction_equation_residual=float(np.max(np.abs(K@gain-upper))),
        ambient_heat_balance_residual_W=float(np.max(np.abs(rejection-upper.sum(axis=0)))),
        extra_steady_response_max_C=increment, conservative_hot_all_cycles_bound_C=rest_test_bound,
        remaining_temperature_margin_C=limit-rest_test_bound,
        joint_rest_current_cap_with_extra_10_10_10W_and_one_degree_reserve_A=float(np.sqrt(max(a2_limit,0.))),
        specified_rest_witness_pass=bool(rest_test_bound <= limit-RESERVE_C))


def main(baseline_path, output):
    guard()
    data=read(baseline_path)
    assert data['schema']=='B_G3_G4_THERMAL_FINITE_SOURCE_SCREEN_V1' and data['all_sampled_source_screens_pass']
    assert (data['on_s'],data['off_zero_loss_s'],data['ambient_C'],data['hot_start_C'],data['limit_C'])==(6,54,40,100,120)
    for k in ('source_audit','protocol','thermal_model','shared_geometry_protocol','selected_geometry','retained_original_G3'):
        assert sha(data[k]['path'])==data[k]['sha256'],k
    motors=[]
    for motor in data['motor_results']:
        ext = [motor['simulated_external_sources_W'][k] for k in ('stator','rotor_and_magnet','housing')]
        rows = [grid(row, ext, data) for row in motor['rows']]
        hot=max(row['conservative_hot_all_cycles_bound_C'] for row in rows)
        discrepancy=abs(rows[0]['conservative_hot_all_cycles_bound_C']-rows[1]['conservative_hot_all_cycles_bound_C'])
        motors.append(dict(tilt_deg=motor['tilt_deg'],temperature_upper_C=hot,
            validated_grid_difference_C=discrepancy,rest_A_cap_with_named_extra_external_heat_and_reserve=min(
                row['joint_rest_current_cap_with_extra_10_10_10W_and_one_degree_reserve_A'] for row in rows),
            rows=rows,specified_rest_witness_pass=bool(discrepancy<=1 and all(row['specified_rest_witness_pass'] for row in rows))))
        print(f"THERMAL_REST_V{motor['tilt_deg']} {hot:.6f} C",flush=True)
    result=dict(schema='B_G3_G4_CONDITIONAL_REST_HEAT_MARGIN_V1',utc=utc(),input_screen=src(baseline_path),
        implementation=src(__file__), bounded_on_seconds=6,bounded_rest_seconds=54,
        off_abs_phase_current_envelope_A=WITNESS_REST_A,
        extra_external_W=EXTRA_EXT_W.tolist(),assumed_limit_C=120,numerical_reserve_C=RESERVE_C,motors=motors,
        all_specified_rest_witnesses_pass=all(row['specified_rest_witness_pass'] for row in motors),
        comparison='Use the zero-rest periodic/hot bound; add K^-1 q_extra for the full cycle. '
                   'The positive transient solution of an extra source present only during REST is componentwise no larger. '
                   'Copper uses the same local R(120C) cap prior to first exit; sign and heat balance are rechecked.',
        thermal_sources_are_continuous_operating_domain_envelope=False,real_thermal_rating_pass=False,G4_pass=False)
    assert output.resolve().parent==R34.resolve()
    with output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2,allow_nan=False);stream.write('\n')
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    main(args.baseline,args.output)
