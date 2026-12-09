"""Fit a common scalar potential basis to complete accepted signed native samples."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path

from g4_certify_coenergy_cells_v3 import certify, derivative
import numpy as np

from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources
from g34_common import guard, read, utc


HERE = Path(__file__).resolve().parent
PROTOCOL = HERE / "g4_coenergy_fit_protocol_v3.json"
TEMPERATURES = [20, 120]
POLE_PAIRS = 3
TORQUE_FACTOR = 1.5 * POLE_PAIRS


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                                  allow_nan=False).encode("utf-8")).hexdigest()


def coordinates(rows):
    return tuple(np.asarray(values) for values in zip(*[
        (row["id_A"], row["iq_A"], math.radians(POLE_PAIRS * row["angle_deg"])) for row in rows], strict=True))


def terms_for(options, protocol):
    max_q, max_harmonic = options
    terms = [term for term in itertools.product(range(protocol["basis_id_degree"] + 1),
              range(max_q + 1), range(0, max_harmonic + 1, protocol["harmonic_step_electrical"]),
              ("cos", "sin")) if term != (0, 0, 0, "cos") and (term[2] or term[3] == "cos")]
    assert len(terms) + 1 <= 256
    return terms


def coordinate_design(coords, terms, scale, order_d=0, order_q=0, order_theta=0):
    id_A, iq_A, angles = coords
    norm_d, norm_q = id_A / scale[0], iq_A / scale[1]
    columns = []
    powers_d, powers_q, oscillations = {}, {}, {}
    for term in terms:
        diff = derivative({term: 1.0}, scale, order_d, order_q, order_theta)
        if not diff:
            columns.append(np.zeros_like(angles))
            continue
        (degree_d, degree_q, harmonic, trig), coefficient = next(iter(diff.items()))
        phase = harmonic, trig
        if phase not in oscillations:
            oscillations[phase] = (np.cos if trig == "cos" else np.sin)(angles * harmonic)
        if degree_d not in powers_d:
            powers_d[degree_d] = norm_d ** degree_d
        if degree_q not in powers_q:
            powers_q[degree_q] = norm_q ** degree_q
        columns.append(coefficient * powers_d[degree_d] * powers_q[degree_q] * oscillations[phase])
    return np.column_stack(columns)


def measured_features(rows, terms, protocol):
    coords = coordinates(rows)
    scale = protocol["current_scale_A"]
    id_A, iq_A, _ = coords
    fd = coordinate_design(coords, terms, scale, order_d=1)
    fq = coordinate_design(coords, terms, scale, order_q=1)
    ftheta = coordinate_design(coords, terms, scale, order_theta=1)
    torque = TORQUE_FACTOR * (iq_A[:, None] * fd - id_A[:, None] * fq + ftheta)
    actual_flux = np.asarray([row["lambda_dq_Wb"] for row in rows])
    actual_torque = np.asarray([row["Te_Nm"] for row in rows])
    actual = np.column_stack([actual_flux, actual_torque])
    return np.stack([fd, fq, torque], axis=1), actual


def fit_plane(design, target, scales):
    weighted_design = (design / scales[None, :, None]).reshape((-1, design.shape[-1]))
    weighted_target = (target / scales[None, :]).ravel()
    col_norm = np.linalg.norm(weighted_design, axis=0)
    if np.any(col_norm == 0):
        raise ValueError("UNIDENTIFIED_POTENTIAL_COLUMN")
    raw, _, rank, singular = np.linalg.lstsq(weighted_design / col_norm, weighted_target, rcond=1e-10)
    if rank != design.shape[-1]:
        raise ValueError(f"INCOMPLETE_FIT_RANK {rank}/{design.shape[-1]}")
    return raw / col_norm, float(singular[0] / singular[-1])


def pick_from_training_only(training, protocol):
    scales = np.asarray([protocol["flux_RMS_scale_Wb"]] * 2 + [protocol["torque_RMS_scale_Nm"]])
    options = []
    for candidate in protocol["basis_candidates_q_degree_max_electrical_harmonic"]:
        terms = terms_for(candidate, protocol)
        errors = []
        results = {}
        try:
            for key, rows in sorted(training.items()):
                matrix, target = measured_features(rows, terms, protocol)
                q_A = np.asarray([row["iq_A"] for row in rows])
                for fold in protocol["cross_validation_current_folds_A"]:
                    held = np.isin(q_A, fold)
                    assert int(np.count_nonzero(held)) == 108 and len(q_A) == 396
                    weights, condition = fit_plane(matrix[~held], target[~held], scales)
                    residual = (matrix[held] @ weights - target[held]) / scales
                    errors.append(dict(tilt_deg=key[0], temperature_C=key[1], q_holdout_A=fold,
                                       weighted_prediction_sse=float(np.sum(residual ** 2)),
                                       predicted_values=residual.size, equilibrated_condition=condition))
                weights, condition = fit_plane(matrix, target, scales)
                constant_gauge_offset = -sum(float(value) for term, value in zip(terms, weights, strict=True)
                                             if term[0] == term[1] == 0 and term[3] == "cos")
                results[key] = dict(coefficients=[constant_gauge_offset, *weights.tolist()],
                                    training_condition=condition)
            rms = math.sqrt(sum(error["weighted_prediction_sse"] for error in errors) /
                            sum(error["predicted_values"] for error in errors))
            options.append(dict(basis=candidate, terms=[(0, 0, 0, "cos"), *terms], per_plane=results,
                                training_cv=errors, training_cv_pooled_RMS=rms, term_count=len(terms) + 1))
        except ValueError as error:
            options.append(dict(basis=candidate, failed_fit=str(error), training_cv=errors, term_count=len(terms) + 1))
    valid = sorted((option for option in options if "per_plane" in option),
                   key=lambda value: (value["training_cv_pooled_RMS"], value["term_count"], value["basis"]))
    ranking = []
    while valid:
        cutoff = valid[0]["training_cv_pooled_RMS"] * 1.01 + 1e-10
        band = sorted((option for option in valid if option["training_cv_pooled_RMS"] <= cutoff),
                      key=lambda value: (value["term_count"], value["training_cv_pooled_RMS"], value["basis"]))
        ranking.extend(band)
        valid = [option for option in valid if option["training_cv_pooled_RMS"] > cutoff]
    return ranking, options


def make_model(option, tilt, protocol, material, source_ref):
    terms = [list(term) for term in option["terms"]]
    model = dict(schema="B_G4_SCALAR_COENERGY_MODEL_V2", terms=terms,
                 coefficients=[option["per_plane"][tilt, temp]["coefficients"] for temp in TEMPERATURES],
                 temperatures_C=TEMPERATURES, current_center_A=protocol["current_center_A"],
                 current_scale_A=protocol["current_scale_A"],
                 domain=dict(id_A=[-2, 2], iq_A=[-82, 82], temperature_C=TEMPERATURES,
                             omega_rad_s=[-500 * math.pi / 30, 500 * math.pi / 30], dq_norm_max_A=83,
                             minimum_differential_inductance_H=protocol["fit_diagnostic_gates"]["min_eigenvalue_H_strict"]),
                 pole_pairs=POLE_PAIRS, Rs20_phase_ohm=material["Rs_phase_20C_ohm"], alpha_R_per_K=0.00393,
                 motor_design_id=material["design_id"],
                 metadata=dict(tilt_deg=tilt, source_table=source_ref, geometry=material,
                               training_only_selection=True, temperatures_fixed_per_task=True,
                               loss_interface_certified=False, physical_temperature_datum_identified=False,
                               potential_gauge="F(0,0,0,T)=0 by convention", formal_G4_release=False))
    model["nominal_model_sha256"] = canonical_hash(model)
    model["actual_parameter_contract_sha256"] = canonical_hash(dict(role="NOMINAL_MAP_CANDIDATE_ONLY", source=source_ref))
    model["actual_realization_sha256"] = canonical_hash(dict(role="NOMINAL", nominal=model["nominal_model_sha256"]))
    return model


def metrics(model, rows, protocol, peak_torque):
    feature, measured = measured_features(rows, [tuple(term) for term in model["terms"]], protocol)
    temperature = np.asarray([row["temperature_C"] for row in rows])
    fraction = (temperature - TEMPERATURES[0]) / (TEMPERATURES[1] - TEMPERATURES[0])
    coeff = ((1-fraction[:, None]) * np.asarray(model["coefficients"][0]) +
              fraction[:, None] * np.asarray(model["coefficients"][1]))
    estimate = np.einsum("nqk,nk->nq", feature, coeff)
    residual = estimate - measured
    flux_relative = np.linalg.norm(residual[:, :2], axis=1) / np.maximum(np.linalg.norm(measured[:, :2], axis=1), 1e-6)
    floor = protocol["fit_diagnostic_gates"]["torque_angular_mean_denominator_floor_Nm"]
    mean_groups = []
    coords = list(dict.fromkeys((row["temperature_C"], row["id_A"], row["iq_A"]) for row in rows))
    for group in coords:
        used = np.asarray([(row["temperature_C"], row["id_A"], row["iq_A"]) == group for row in rows])
        source_mean = float(measured[used, 2].mean())
        discrepancy = float(residual[used, 2].mean())
        mean_groups.append(dict(temperature_C=group[0], id_A=group[1], iq_A=group[2], count=int(used.sum()),
                                native_sample_mean_Nm=source_mean, predicted_mean_difference_Nm=discrepancy,
                                mean_torque_relative=abs(discrepancy)/max(abs(source_mean), floor)))
    return dict(sample_count=len(rows), maximum_flux_vector_relative=float(max(flux_relative)),
                maximum_torque_absolute_Nm=float(max(np.abs(residual[:, 2]))),
                maximum_torque_on_training_peak_normalized=float(max(np.abs(residual[:, 2])) / peak_torque),
                maximum_torque_local_floor_normalized=float(max(np.abs(residual[:, 2]) / np.maximum(np.abs(measured[:, 2]), floor))),
                torque_sample_means=mean_groups,
                maximum_all_angle_mean_torque_relative=max((item["mean_torque_relative"] for item in mean_groups if item["count"] == 12), default=None))


def evaluate_H(model, mesh_report):
    terms = [tuple(term) for term in model["terms"]]
    coord = (np.array([0]), np.array([60]), np.array([0]))
    baseline = {}
    for item in mesh_report["point_checks"]:
        if item["tilt_deg"] == model["metadata"]["tilt_deg"]:
            baseline[item["temperature_C"]] = item["finest_incremental_dq_H"]
    output = []
    for temperature, weights in zip(TEMPERATURES, model["coefficients"], strict=True):
        dd = (coordinate_design(coord, terms, model["current_scale_A"], order_d=2) @ weights)[0]
        qq = (coordinate_design(coord, terms, model["current_scale_A"], order_q=2) @ weights)[0]
        cross = (coordinate_design(coord, terms, model["current_scale_A"], order_d=1, order_q=1) @ weights)[0]
        incremental = np.array([[dd, cross], [cross, qq]])
        fine = np.asarray(baseline[temperature])
        output.append(dict(temperature_C=temperature, fitted_differential_H=incremental.tolist(),
                           finest_native_centered_incremental_H=fine.tolist(),
                           Frobenius_relative_difference=float(np.linalg.norm(incremental-fine) / np.linalg.norm(fine))))
    return output


def run_fit(roles, tilt_rows, mesh_report, source_ref, protocol):
    training = {(tilt, temp): [row for row in roles["map_train"] if row["tilt_deg"] == tilt and row["temperature_C"] == temp]
                 for tilt, temp in itertools.product([20, 21], TEMPERATURES)}
    assert all(len(rows) == 396 for rows in training.values())
    ranked, options = pick_from_training_only(training, protocol)
    reports = []
    selected = None
    for option in ranked:
        models = {tilt: make_model(option, tilt, protocol, tilt_rows[tilt], source_ref) for tilt in [20, 21]}
        screens = {tilt: certify(data) for tilt, data in models.items()}
        reports.append(dict(basis=option["basis"], training_cv=option["training_cv_pooled_RMS"],
                            coenergy_cell_screens=screens))
        if all(item["passed"] for item in screens.values()):
            selected = dict(option=option["basis"], term_count=option["term_count"], models=models,
                            coenergy_cell_screens=screens)
            break
    summary = dict(training_trials=[{key: value for key, value in option.items() if key not in ("terms", "per_plane")} for option in options],
                   full_domain_training_candidate_screens=reports, selection_frozen_before_holdout=True)
    if selected is None:
        return dict(**summary, status="NO_TRAINING_CANDIDATE_PASSED_FULL_DOMAIN_SCREEN",
                    independent_holdouts_opened=False, fit_diagnostic_pass=False, models={})
    checks = {}
    gate = protocol["fit_diagnostic_gates"]
    for tilt, data in selected["models"].items():
        peak = max(abs(row["Te_Nm"]) for temp in TEMPERATURES for row in training[tilt, temp])
        metrics_by_role = {role: metrics(data, [row for row in roles[role] if row["tilt_deg"] == tilt], protocol, peak)
                           for role in ("map_train", "map_holdout_angle", "map_holdout_T80")}
        differential = evaluate_H(data, mesh_report)
        fit_gates = {
            "flux": all(row["maximum_flux_vector_relative"] <= gate["flux_vector_max_relative"] for row in metrics_by_role.values()),
            "pointwise_torque": all(row["maximum_torque_on_training_peak_normalized"] <= gate["torque_pointwise_on_motor_native_peak_scale_max_relative"]
                                    for row in metrics_by_role.values()),
            "angular_mean_torque": all(row["maximum_all_angle_mean_torque_relative"] <= gate["torque_angular_mean_on_same_signed_condition_max_relative"]
                                       for name, row in metrics_by_role.items() if name != "map_holdout_T80"),
            "differential_inductance_H": max(item["Frobenius_relative_difference"] for item in differential)
                                        <= gate["anchor_differential_H_frobenius_relative"],
        }
        checks[tilt] = dict(roles=metrics_by_role, differential_checks=differential,
                            native_training_peak_torque_Nm=peak, gates=fit_gates, passes_fit_diagnostics=all(fit_gates.values()))
    return dict(**summary, status="TRAINING_MODEL_AND_INDEPENDENT_MEASUREMENT_FIT_DIAGNOSTICS_EVALUATED",
                independent_holdouts_opened=True, selected_basis=selected["option"], selected_term_count=selected["term_count"],
                controls_ready=False, models=selected["models"], fit_diagnostics=checks,
                fit_diagnostic_pass=all(row["passes_fit_diagnostics"] for row in checks.values()))


def synthetic_trial(protocol):
    def analytic(tilt, temperature, id_A, iq_A, angle_deg):
        field_angle = math.radians(3 * angle_deg)
        excitation = 0.38 - 0.00042 * (temperature - 20) + 0.003 * (tilt - 20)
        Ld, Lq, cross = 0.0015, 0.0036, -0.00042
        xi, cogging, quartic = 0.005, 0.05, -5e-9
        ld = excitation + Ld * id_A + cross * iq_A + xi * math.cos(6 * field_angle)
        lq = Lq * iq_A + cross * id_A + 4 * quartic * iq_A ** 3
        ftheta = -6 * (cogging + xi * id_A) * math.sin(6 * field_angle)
        return dict(tilt_deg=tilt, temperature_C=temperature, id_A=id_A, iq_A=iq_A, angle_deg=angle_deg,
                    lambda_dq_Wb=[ld, lq], Te_Nm=TORQUE_FACTOR * (ld * iq_A - lq * id_A + ftheta))

    roles = dict(map_train=[analytic(*coordinates) for coordinates in itertools.product(
        [20, 21], TEMPERATURES, [-2, 0, 2], [-82, -80, -60, -40, -20, 0, 20, 40, 60, 80, 82], np.arange(12) * 20 / 12)],
        map_holdout_angle=[analytic(*coordinates) for coordinates in itertools.product(
        [20, 21], TEMPERATURES, [0], [-82, 0, 80, 82], (np.arange(12) + 0.5) * 20 / 12)],
        map_holdout_T80=[analytic(*coordinates) for coordinates in itertools.product(
        [20, 21], [80], [-1.25, 0, 1.25], [-70, -31, 0, 33, 70], [1.25, 7.0833333333, 12.9166666667])])
    mesh = dict(point_checks=[dict(tilt_deg=tilt, temperature_C=temperature,
                                   finest_incremental_dq_H=[[0.0015, -0.00042], [-0.00042, 0.0036 - 6e-8 * 60 ** 2]])
                              for tilt, temperature in itertools.product([20, 21], TEMPERATURES)])
    material = {tilt: dict(design_id=f"SYNTHETIC_FIT_FIXTURE_V{tilt}", Rs_phase_20C_ohm=0.033) for tilt in [20, 21]}
    result = run_fit(roles, material, mesh, "ANALYTIC_ORDINARY_NONLINEAR_ROTOR_FIXTURE_ONLY", protocol)
    assert result["fit_diagnostic_pass"] and result["selected_basis"][0] >= 4, result.get("status")
    assert all(report["roles"]["map_holdout_T80"]["maximum_torque_absolute_Nm"] < 1e-7 for report in result["fit_diagnostics"].values())
    return dict(result, input_class="analytic fixture, no native evidence", software_fixture_pass=True)


def main(args):
    guard()
    assert args.output.resolve().is_relative_to(WORK.resolve())
    protocol = read(PROTOCOL)
    if args.synthetic_trial:
        report = synthetic_trial(protocol)
    else:
        assert args.snapshot
        snapshot = read(args.snapshot)
        assert snapshot["schema"] == "B_G4_NATIVE_QUEUE_SNAPSHOT_V3"
        check_sources([snapshot["manifest"], snapshot["collector"], *snapshot["checked_native_sources"]])
        manifest = read(snapshot["manifest"]["path"])
        check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
        assert snapshot["static_training_inputs_eligible"] and not snapshot["static_failed_points"]
        assert snapshot["static_role_counts"] == dict(map_train=1584, map_holdout_angle=192, map_holdout_T80=90, static_mesh_anchor=96)
        candidate = read(HERE / "g4_independent_candidate_protocol_v3.json")
        material = {item["tilt_deg"]: dict(design_id=item["config"]["design_id"], **item["derived"])
                    for item in candidate["motors"] if item["tilt_deg"] in (20, 21)}
        report = run_fit(snapshot["measured_static_roles"], material, snapshot["static_mesh_anchor_gate"], source(args.snapshot), protocol)
    write_new(args.output, dict(schema="B_G4_SIGNED_NATIVE_FIT_DIAGNOSTICS_V3", utc=utc(), source=source(Path(__file__)),
                              protocol=source(PROTOCOL), certificate_code=source(HERE / "g4_certify_coenergy_cells_v3.py"),
                              formal_G4_release=False, real_thermal_rating_pass=False, **report))
    print(f"COENERGY_FIT {report['status']} diagnostics={report['fit_diagnostic_pass']} {args.output}", flush=True)
    guard()
    if not report["fit_diagnostic_pass"]:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--synthetic-trial", action="store_true")
    options = parser.parse_args()
    assert options.synthetic_trial != bool(options.snapshot)
    main(options)
