"""Fit measured static field training data with differential-energy constraints."""
import argparse
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import LinearConstraint, minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_certify_coenergy_cells_v3 import PERIOD, certify, screen_temperature
from g4_fit_native_coenergy_v3 import (
    PROTOCOL, TEMPERATURES, TORQUE_FACTOR, coordinate_design, evaluate_H, make_model,
    measured_features, metrics,
)
from g4_native_queue_runner_v3 import check_sources, source, static_mesh_gate, write_new
from h22_S_partial_training_diagnostic_v1 import GEOMETRY, NEW
from h22_S_v20_training_gap_batch_v1 import BATCH_RESULT, MANIFEST
from h22_S_v20_verified_field_coverage_v1 import COLD, SNAPSHOT


def energy_features(coords, terms, scale):
    dd = coordinate_design(coords, terms, scale, order_d=2)
    dq = coordinate_design(coords, terms, scale, order_d=1, order_q=1)
    qq = coordinate_design(coords, terms, scale, order_q=2)
    return np.stack((dd, dq, qq), axis=1)


def current_inverse_features(q, theta, terms, scale):
    d0 = (np.zeros_like(q), q, theta)
    return TORQUE_FACTOR * (
        coordinate_design(d0, terms, scale, order_d=1) +
        q[:, None] * coordinate_design(d0, terms, scale, order_d=1, order_q=1) +
        coordinate_design(d0, terms, scale, order_q=1, order_theta=1))


def rayleigh_rows(features, coefficients):
    x, y, z = (features @ coefficients).T
    H = np.stack((x, y, y, z), axis=1).reshape(-1, 2, 2)
    eig, v = np.linalg.eigh(H)
    u, w = v[:, :, 0].T
    row_mix = np.column_stack((u*u, 2*u*w, w*w))
    return eig[:, 0], np.einsum("nr,nrk->nk", row_mix, features)


def with_gauge(terms, coefficients):
    gauge = -sum(float(w) for term, w in zip(terms, coefficients, strict=True)
                 if term[0] == term[1] == 0 and term[3] == "cos")
    return [gauge, *coefficients.tolist()]


def constrained_plane(rows, terms, protocol):
    obs, target = measured_features(rows, terms, protocol)
    scales = np.array([protocol["flux_RMS_scale_Wb"]]*2 + [protocol["torque_RMS_scale_Nm"]])
    F = (obs/scales[None, :, None]).reshape(-1, len(terms))
    b = (target/scales).ravel()
    scale = protocol["current_scale_A"]
    norms = np.linalg.norm(F, axis=0)
    U, s, Vt = np.linalg.svd(F / norms, full_matrices=False)
    assert s[-1] > s[0] * 1e-10
    transform = Vt.T / s[None, :] / norms[:, None]
    reference = transform @ (U.T @ b)
    move = np.zeros(len(terms))
    coefficients = reference
    # Points propose constraints. Only the independent interval-cover check can certify the domain.
    d, q, angle = (a.ravel() for a in np.meshgrid(
        np.linspace(-scale[0], scale[0], 3), np.linspace(-scale[1], scale[1], 41),
        np.linspace(0, PERIOD, 72, endpoint=False), indexing="ij"))
    features = energy_features((d, q, angle), terms, scale)
    slope_grid = current_inverse_features(q[d == 0], angle[d == 0], terms, scale)
    original_floor = protocol["fit_diagnostic_gates"]["min_eigenvalue_H_strict"]
    H_buffer = 20 * original_floor
    slope_buffer = 0.005
    constraints, lower, iterations = [], [], []
    for step in range(20):
        low_H, differential_rows = rayleigh_rows(features, coefficients)
        slope = slope_grid @ coefficients
        log = dict(iteration=step, min_grid_H_H=float(np.min(low_H)),
                   min_grid_Id0_Te_slope_Nm_A=float(np.min(slope)), constraints_used=len(lower))
        iterations.append(log)
        idx = np.argsort(low_H, kind="stable")[:16]
        ids = np.argsort(slope, kind="stable")[:8]
        additions = [(differential_rows[i], H_buffer) for i in idx if low_H[i] < H_buffer - 1e-9]
        additions += [(slope_grid[i], slope_buffer) for i in ids if slope[i] < slope_buffer - 1e-8]
        if not additions:
            screen = screen_temperature([(0, 0, 0, "cos"), *terms], with_gauge(terms, coefficients),
                                        scale, TORQUE_FACTOR, original_floor)
            log["interval_trial"] = screen
            point = screen["counterexample"]
            if screen["passed"] or point is None:
                break
            probe = tuple(np.array([point[k]]) for k in ("Id_A", "Iq_A", "theta_e_rad"))
            value, direction = rayleigh_rows(energy_features(probe, terms, scale), coefficients)
            if value[0] < original_floor:
                additions.append((direction[0], H_buffer))
            if point["nominal_Id0_Te_derivative_Nm_per_A"] <= 0:
                additions.append((current_inverse_features(probe[1], probe[2], terms, scale)[0], slope_buffer))
            if not additions:
                break
        for row, bound in additions:
            whitened = row @ transform
            size = np.linalg.norm(whitened)
            constraints.append(whitened/size)
            lower.append((bound-row @ reference)/size)
        C = np.asarray(constraints)
        fit = minimize(lambda x: 0.5 * x @ x, move, jac=lambda x:x, method="SLSQP",
                       constraints=LinearConstraint(C, lower, np.full(len(lower), np.inf)),
                       options=dict(ftol=1e-10, maxiter=150))
        log.update(optimizer_success=bool(fit.success), optimizer_message=fit.message,
                   maximum_normalized_cut_violation=float(np.max(np.asarray(lower) - C @ fit.x)))
        if not fit.success and log["maximum_normalized_cut_violation"] > 1e-7:
            break
        move = fit.x
        coefficients = reference + transform @ move
    return dict(coefficients=with_gauge(terms, coefficients), projection_cost=float(move @ move),
                pointwise_constraints_diagnostic=iterations)


def run(after_batch):
    guard()
    path = BATCH_RESULT if after_batch else SNAPSHOT
    dataset = read(path)
    if after_batch:
        assert dataset["manifest"] == source(MANIFEST) and not dataset["blind_outcomes_read"]
        check_sources(dataset["new_native_receipts"])
    else:
        assert not dataset["old_blind_holdout_outputs_opened"]
        check_sources(dataset["loaded_sources"])
    origin = read(COLD)
    frozen = read(origin["freeze_plan"]["path"])
    layout = read(frozen["prior_coordinate_rank_proposal"]["path"])
    check_sources([origin["freeze_plan"], frozen["prior_coordinate_rank_proposal"], frozen["original_manifest"]])
    measured = dataset["measured_table"]
    check_sources(r["raw_waveform"] for r in measured)
    assert len(measured) == (500 if after_batch else 452)
    p = read(PROTOCOL)
    material, = [row["derived"] for row in read(GEOMETRY)["motors"] if row["tilt_deg"] == 20]
    results = []
    for family in layout["family_terms"]:
        terms = [tuple(t) for t in family["terms"]]
        by_plane = {(20, T): constrained_plane([r for r in measured if r["temperature_C"] == T], terms, p)
                    for T in TEMPERATURES}
        candidate = dict(basis=family["name"], terms=[(0, 0, 0, "cos"), *terms], per_plane=by_plane)
        model = make_model(candidate, 20, p, material, source(path))
        report = certify(model)
        score = metrics(model, measured, p, max(abs(r["Te_Nm"]) for r in measured))
        results.append(dict(basis=family["name"], coefficient_content_sha256=model["nominal_model_sha256"],
                            training_fit=score, full_domain=report, temperature_fit={
                                T: {k:v for k,v in row.items() if k != "coefficients"} for (_, T), row in by_plane.items()}))
        results[-1]["model_for_post_fit_numeric_checks"] = model
        print("H22_TRAINING_CONSTRAINED", family["name"], "whole_domain", report["passed"],
              "flux", score["maximum_flux_vector_relative"], "torque",
              score["maximum_torque_on_training_peak_normalized"], flush=True)
    # Check retained differential reference after all candidate fits. It did not enter the objective or constraints.
    mesh = static_mesh_gate(read(frozen["original_manifest"]["path"]))
    for result in results:
        result["independent_retained_differential_H_comparison"] = evaluate_H(
            result.pop("model_for_post_fit_numeric_checks"), mesh)
    out = NEW / f"S_release/h22_S_constrained_partial_training_{len(measured)}.json"
    write_new(out, dict(schema="B_H22_CONSTRAINED_PARTIAL_V20_FIT_DIAGNOSTIC_V1", utc=utc(),
        source_snapshot=source(path), inputs=[source(PROTOCOL), source(GEOMETRY), source(Path(__file__)),
            frozen["prior_coordinate_rank_proposal"], frozen["original_manifest"]], scored_candidates=results,
        independent_holdouts_opened=False, field_model_released=False, S_trajectories_run=0, G4_pass=False))
    print("H22_S_CONSTRAINED_PARTIAL_FIT_RETAINED", out, flush=True)
    guard()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--after-first-batch", action="store_true")
    run(p.parse_args().after_first_batch)
