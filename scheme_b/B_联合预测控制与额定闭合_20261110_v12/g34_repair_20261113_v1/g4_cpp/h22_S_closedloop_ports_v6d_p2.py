"""Bind the V6d-Full-10A native loss (kernel v3) with exact electrical-period phase-averaged nominal tangent A20.

Strictly additive v6d_p2 port: preserves v1..v6d and all historical files untouched.
Physical diagnosis (2026-12-25, preserved in S004_S011_development_v1):
- The actual H22 FEA static field map contains slot-harmonic torque ripple (harmonics [0, 6, 12, 18, 24, 30, 36, 48]),
  whose local slope dTe/dtheta_mech oscillates in [-562.47, +882.73] N*m/rad every 20 deg mech (60 deg elec).
- Freezing a single-point tangent A20 at theta_0 = 2.048726 rad (352.15 deg elec) captured dTe/dtheta_mech = +893.55 N*m/rad,
  overpowering shaft stiffness -k/(N^2*J) = -222.23 s^-2 by 16x and creating 3 artificial unstable poles (+55.5..+57.1 s^-1).
- Here, the ACTUAL plant and inner nominal current controller (prepare/inverse/PI with exact lambda_theta decoupling)
  keep the 100% full-harmonic H22 static map + V6d-Full-10A dynamic loss + unilateral contact law unchanged.
- ONLY the 20-state LTI tangent predictor matrix A20 (Phi/Gamma_iqref/Gamma_load/drift) is linearized on the exact
  analytical electrical-period phase average (harmonic == 0 projection) of the same H22 nominal motor.
"""
import copy
import json
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import expm
from scipy.optimize import brentq

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "g4")]

from g4_backend import NativeMap, array, model_dict, model_from_dict
from g4_fourway_driver_v2 import Plant
from g4_native_queue_runner_v3 import source
from g4_nominal_cache_fullH_v1 import build_nominal_cache, spec_dict
from g4_signed_loss_backend_v1 import canonical_hash
from h22_S_closedloop_ports_v6d import (
    QualifiedContactPlantV6d,
    QualifiedH22V6d,
    QualifiedNativeLossV6d,
    contact_torques,
    qualify,
)
from h22_S_nominal_binding_v1 import ContactNominalSpec, NEW


V1_OBSERVED_FAILURE = NEW / "S_release/S004_S011_development_v1/observed_development_results.json"


def phase_average_model(m):
    """Exact analytical electrical-period average of the trigonometric-polynomial static potential (harmonic == 0)."""
    d = copy.deepcopy(model_dict(m))
    idx = [i for i, term in enumerate(d["terms"]) if term[2] == 0]
    if not idx:
        raise ValueError("NO_HARMONIC_ZERO_TERMS_IN_STATIC_MODEL")
    d["terms"] = [d["terms"][i] for i in idx]
    d["coefficients"] = [[row[i] for i in idx] for row in d["coefficients"]]
    d["metadata"] = dict(
        d["metadata"],
        phase_averaged_electrical_period_projection=True,
        retained_harmonics=[0],
    )
    return model_from_dict(d)


def build_contact_cache(spec, authority, backend):
    """Build stable phase-averaged 20-state tangent cache bound to full-harmonic H22 spec + V6d signed losses."""
    m_avg = phase_average_model(spec.motors[0])
    models_avg = (m_avg,) * 3
    T = spec.PM_temperature_C
    target = spec.operating_load_Nm / 3.0
    z_avg = np.zeros(20)
    iq_avg = np.zeros(3)
    nm = NativeMap(backend, m_avg)
    try:
        for j, (ratio, k, gap) in enumerate(zip(spec.N, spec.k, spec.contact_half_gap_rad, strict=True)):
            theta = ratio * (gap + target / k)

            def err(q):
                return nm.electrical_rhs((0.0, q), (0.0, 0.0), m_avg.pole_pairs * theta, T, 0.0)["torque_Nm"] - target / ratio

            assert err(-80.0) < 0.0 < err(80.0)
            iq = brentq(err, -80.0, 80.0, xtol=1e-11)
            assert abs(err(iq)) < 1e-8
            R = m_avg.Rs20 * (1.0 + m_avg.alpha_R * (spec.winding_temperature_C - 20.0))
            z_avg[4 * j] = theta
            z_avg[4 * j + 3] = iq_avg[j] = iq
            z_avg[15 + 2 * j] = R * iq
    finally:
        nm.close()

    spec_avg = ContactNominalSpec(
        spec.motor_design_id,
        models_avg,
        spec.rotor_J,
        spec.b,
        spec.N,
        spec.k,
        spec.c,
        spec.Jbeta,
        spec.bbeta,
        spec.bus_V,
        spec.winding_temperature_C,
        spec.PM_temperature_C,
        spec.kp,
        spec.ki,
        tuple(z_avg),
        tuple(iq_avg),
        spec.operating_load_Nm,
        spec.nodes_s,
        spec.PI_gain_rule,
        spec.contact_half_gap_rad,
    )

    engine = build_nominal_cache(spec_avg, backend)
    payload_full = spec_dict(spec)
    payload_avg = spec_dict(spec_avg)
    loss_specs = [authority.loss_spec.to_dict()] * 3
    key_full = canonical_hash(dict(nominal_spec=payload_full, nominal_losses=loss_specs))
    plant = Plant(
        spec_avg.motors,
        spec_avg.rotor_J,
        spec_avg.b,
        spec_avg.N,
        spec_avg.k,
        spec_avg.c,
        spec_avg.Jbeta,
        spec_avg.bbeta,
        spec_avg.bus_V,
        "NOMINAL_RESOURCES",
        canonical_hash([model_dict(m) for m in spec_avg.motors]),
        spec_avg.motor_design_id,
        key_full,
        "NOMINAL_ONLY",
        "NO_ACTUAL_STATE_OR_PROFILE",
    )
    native = QualifiedContactPlantV6d(backend, plant, authority, spec_avg.contact_half_gap_rad)
    try:
        z = array(spec_avg.operating_state20, (20,))
        V = np.zeros((3, 2))
        Tv = np.full(3, spec_avg.PM_temperature_C)
        Tw = np.full(3, spec_avg.winding_temperature_C)

        def correction(x):
            out = np.zeros(20)
            out[:14] = native.rhs(x[:14], V, 0, Tv, Tw=Tw)[0] - native.base.rhs(x[:14], V, 0, Tv, Tw=Tw)[0]
            return out

        f = np.asarray(engine["f0_20"]) + correction(z)
        assert np.max(np.abs(f)) < 1e-5, f
        A = np.asarray(engine["A20"])
        for j, h in enumerate(engine["finite_difference_steps"]):
            v = np.zeros(20)
            v[j] = h
            A[:, j] += (correction(z + v) - correction(z - v)) / (2 * h)

        max_real_eig = float(np.max(np.real(np.linalg.eigvals(A))))
        assert max_real_eig < 1e-6, f"UNSTABLE_PHASEAVG_TANGENT_A20: max_real_eig={max_real_eig}"
        assert A[1, 0] < 0.0 and A[5, 4] < 0.0 and A[9, 8] < 0.0, (A[1, 0], A[5, 4], A[9, 8])

        block = np.zeros((25, 25))
        block[:20, :20] = A
        block[:20, 20:23] = engine["B20x3"]
        block[:20, 23] = engine["E20"]
        block[:20, 24] = f
        F = [expm(block * t) for t in spec_avg.nodes_s]
        _, trace = native.rhs(z[:14], V, 0, Tv, Tw=Tw)
        independent = contact_torques(
            z, np.asarray(spec_avg.k), np.asarray(spec_avg.c),
            np.asarray(spec_avg.N), np.asarray(spec_avg.contact_half_gap_rad),
        )
        assert np.max(np.abs(independent - trace["actual_branch_torque_Nm"])) < 1e-8
    finally:
        native.close()

    engine.update(
        schema="B_H22_CONTACT_AND_NATIVE_SIGNED_LOSS_PHASEAVG_TANGENT_CACHE_V3_V6DP2",
        nominal_input=payload_avg,
        nominal_spec_sha256=canonical_hash(payload_full),
        tangent_spec_sha256=canonical_hash(payload_avg),
        nominal_model_sha256=key_full,
        passive_loss_specs=loss_specs,
        passive_loss_model_sha256=[canonical_hash(q) for q in loss_specs],
        A20=A.tolist(),
        f0_20=f.tolist(),
        Phi=[v[:20, :20].tolist() for v in F],
        Gamma_iqref=[v[:20, 20:23].tolist() for v in F],
        Gamma_load=[v[:20, 23].tolist() for v in F],
        drift=[v[:20, 24].tolist() for v in F],
        A20_max_real_eig=max_real_eig,
        phase_averaged_nominal_tangent=True,
        full_harmonic_actual_plant_and_inner_PI_preserved=True,
        passive_losses_enter_nominal_prediction=True,
        contact_law_enters_nominal_prediction=True,
        local_contact_output=True,
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE) if V1_OBSERVED_FAILURE.is_file() else None,
        G4_pass=False,
        formal_G4_cache_accepted=False,
    )
    engine.pop("content_sha256")
    engine["content_sha256"] = canonical_hash(engine)
    return json.loads(json.dumps(engine))
