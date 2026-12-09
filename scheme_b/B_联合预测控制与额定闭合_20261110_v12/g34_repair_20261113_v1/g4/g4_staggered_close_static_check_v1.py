"""Exercise lock prerequisites, numeric gates and independent arithmetic without new FEA."""
from copy import deepcopy
from pathlib import Path
import argparse
import math

import numpy as np

from g4_staggered_close_static_v1 import (
    EVIDENCE, GEOMETRY, PROTOCOL, actual_material, ensure_sealed_sources, fit_gate, guard,
    make_model, metrics, read, source, utc, verify_model_hash, write_new)
from g4_staggered_fit_v1 import candidates_from_training


def run(out, pilot_path, view_path):
    guard()
    view = read(view_path)
    holdouts = read(view['freeze_plan']['path'])
    layout = read(holdouts['prior_coordinate_rank_proposal']['path'])
    protocol = read(PROTOCOL)
    try:
        ensure_sealed_sources(read(pilot_path), view_path)
    except AssertionError:
        pass
    else:
        raise ValueError('The 401/1584 checkpoint must not be eligible for a production fit')

    def point(m, T, row):
        d, q = row['id_A'], row['iq_A']
        theta = math.radians(3*row['angle_deg'])
        Psi = .38-.00042*(T-20)+.003*(m-20)
        Ld,Lq,Ldq = .0015,.0036,-.00042
        k36,k48 = .002+d*1e-4,.004+q*1e-5
        ld = Psi + Ld*d + Ldq*q+1e-4*math.cos(36*theta)
        lq = Lq*q + Ldq*d +1e-5*math.sin(48*theta)-2e-9*q**3
        tau = 4.5*(q*ld-d*lq-36*k36*math.sin(36*theta)+48*k48*math.cos(48*theta))
        return dict(row,tilt_deg=m,temperature_C=T,lambda_dq_Wb=[ld,lq],Te_Nm=tau)

    planes = {(m,T):[point(m,T,p) for p in layout['training_coordinates_each_temperature_and_motor']]
              for m in (20,21) for T in (20,120)}
    ranked, detail = candidates_from_training(planes,layout,protocol)
    real_geometry = actual_material()
    checks = {}
    # Metadata is read back from the real plans; coefficients here are entirely analytic.
    for m in (20,21):
        model = make_model(ranked[0],m,protocol,real_geometry[m],'SOFTWARE_FIXTURE_WITH_NO_NATIVE_TARGETS')
        assert verify_model_hash(model)
        modified = deepcopy(model); modified['coefficients'][0][0] += 1e-3
        assert not verify_model_hash(modified)
        training = planes[(m,20)]+planes[(m,120)]
        scale = max(abs(row['Te_Nm']) for row in training)
        limits = protocol['fit_diagnostic_gates']
        summary = {}
        angle = [point(m,row['temperature_C'],row) for row in holdouts['fresh_angle_holdouts_each_motor']]
        warm = [point(m,80,row) for row in holdouts['fresh_T80_holdouts_each_motor']]
        for name, data, n_rings in (('train',training,66),('angle',angle,8),('80C',warm,0)):
            score = metrics(model,data,protocol,scale)
            assert all(fit_gate(score,limits,n_rings).values())
            summary[name] = dict(max_torque_error_Nm=score['maximum_torque_absolute_Nm'],
                                 ring_count=n_rings,count=len(data))
        bad = deepcopy(angle)
        for row in bad:
            if row['temperature_C']==20 and row['iq_A']==0:
                row['Te_Nm'] += .03
        failed = fit_gate(metrics(model,bad,protocol,scale),limits,8)
        assert failed['flux'] and failed['torque_pointwise'] and not failed['torque_angular_mean']
        try:
            fit_gate(metrics(model,angle[:-1],protocol,scale),limits,8)
        except AssertionError:
            pass
        else:
            raise ValueError('Incomplete angular ring escaped completeness check')
        checks[str(m)] = dict(scores=summary,bad_angular_mean_with_good_pointwise_rejected=True,
                              omitted_ring_point_rejected=True,changed_coefficient_hash_rejected=True)
    assert np.isfinite([row['pooled_RMS'] for row in detail]).all()
    assert out.resolve().parent == EVIDENCE.resolve()
    write_new(out,dict(schema='B_G4_STAGGERED_STATIC_CLOSE_SOFTWARE_CHECK_V1',utc=utc(),
        source=source(Path(__file__)),map=source(view_path),pilot=source(pilot_path),geometry=source(GEOMETRY),
        partial_readback_rejected_before_selection=True,selected_fixture_basis=ranked[0]['basis'],
        checks=checks,real_holdouts_dispatched=0,real_fit=False,G4_pass=False))
    print('G4_STATIC_CLOSURE_SOFTWARE_TEST_PASS',out,flush=True)
    guard()


if __name__ == '__main__':
    p=argparse.ArgumentParser()
    for name in ('view','pilot','out'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    run(a.out,a.pilot,a.view)
