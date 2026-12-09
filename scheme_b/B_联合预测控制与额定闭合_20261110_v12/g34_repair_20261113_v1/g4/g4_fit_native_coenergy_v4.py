"""Bind the actual motor metadata and persist the model choice before evaluating holdouts."""
import argparse
import itertools
from pathlib import Path

from g4_certify_coenergy_cells_v3 import certify
from g4_fit_native_coenergy_v3 import (
    HERE, PROTOCOL, TEMPERATURES, canonical_hash, evaluate_H, make_model,
    metrics, pick_from_training_only,
)
from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources
from g34_common import guard, read, utc


GEOMETRY = HERE / "g4_independent_candidate_protocol_v3.json"
COUNTS = dict(map_train=1584, map_holdout_angle=192, map_holdout_T80=90, static_mesh_anchor=96)


def validate_input(snapshot_path, setup_audit_path):
    snapshot = read(snapshot_path)
    setup = read(setup_audit_path)
    assert snapshot["schema"] == "B_G4_NATIVE_QUEUE_SNAPSHOT_V3"
    assert setup["schema"] == "B_G4_SAVED_NATIVE_SETUP_READBACK_V3"
    assert snapshot["manifest"] == setup["manifest"]
    check_sources([snapshot["manifest"], snapshot["collector"], setup["source"], *snapshot["checked_native_sources"]])
    manifest = read(snapshot["manifest"]["path"])
    check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
    motors = set(manifest["motors"])
    assert motors == {20, 21}
    candidates = read(GEOMETRY)
    material = {}
    for item in candidates["motors"]:
        tilt = item["tilt_deg"]
        if tilt not in motors:
            continue
        derived = dict(item["derived"])
        assert derived["design_id"] == item["config"]["design_id"]
        assert derived["rotor_inertia_kg_m2"] > 0 and derived["Rs_phase_20C_ohm"] > 0
        material[tilt] = derived
    assert set(material) == motors and material[20]["design_id"] != material[21]["design_id"]
    for field in ("Rs_phase_20C_ohm", "copper_mass_kg", "stator_steel_mass_kg", "rotor_steel_mass_kg", "magnet_mass_kg"):
        assert material[20][field] == material[21][field]
    checked_static = {row["label"] for row in setup["completed_native_readbacks"] if row["group"].startswith(("static_", "map_"))}
    expected_static = {job["label"] for job in manifest["jobs"] if job["kind"] == "static"}
    availability = dict(complete_role_counts=snapshot["static_role_counts"] == COUNTS,
                        independent_axis_value_and_field_checks=snapshot["static_training_inputs_eligible"] and not snapshot["static_failed_points"],
                        all_completed_static_job_native_settings_checked=checked_static == expected_static,
                        all_four_distinct_mesh_ranges_read_back=setup["all_four_static_mesh_profiles_distinct"],
                        no_failed_saved_native_configuration_readbacks=not setup["failed_native_readbacks"])
    return snapshot, material, availability


def fit_and_freeze(snapshot, material, availability, sources, output):
    assert all(availability.values()), availability
    protocol = read(PROTOCOL)
    roles = snapshot["measured_static_roles"]
    training_table = roles["map_train"]
    check_sources(row["raw_waveform"] for row in training_table)
    training = {(tilt, temperature): [row for row in training_table if row["tilt_deg"] == tilt
                                      and row["temperature_C"] == temperature]
                for tilt, temperature in itertools.product(sorted(material), TEMPERATURES)}
    assert all(len(rows) == 396 for rows in training.values())
    ranked, candidates = pick_from_training_only(training, protocol)
    tried = []
    selected = None
    for choice in ranked:
        models = {tilt: make_model(choice, tilt, protocol, material[tilt], sources["snapshot"]) for tilt in sorted(material)}
        domains = {tilt: certify(model) for tilt, model in models.items()}
        passed = all(row["passed"] for row in domains.values())
        tried.append(dict(basis=choice["basis"], training_cv_RMS=choice["training_cv_pooled_RMS"],
                          cell_screens=domains, candidate_models=models, eligible_from_training=passed))
        if passed:
            selected = tried[-1]
            break
    freeze_path = output.with_name(output.stem + "_training_freeze.json")
    compact_trials = [{key: value for key, value in entry.items() if key not in ("terms", "per_plane")}
                      for entry in candidates]
    freeze = dict(schema="B_G4_NATIVE_FIT_TRAINING_FREEZE_V4", utc=utc(), sources=sources,
                  training_table_canonical_sha256=canonical_hash(training_table), training_trials=compact_trials,
                  domain_attempts=tried, selected_model_sha256=None if selected is None else {
                      tilt: model["nominal_model_sha256"] for tilt, model in selected["candidate_models"].items()},
                  no_holdout_scores_used_or_calculated=True, formal_G4_release=False)
    write_new(freeze_path, freeze)
    result = dict(schema="B_G4_SIGNED_NATIVE_FIT_DIAGNOSTICS_V4", utc=utc(), sources=sources,
                  training_freeze=source(freeze_path), formal_G4_release=False, real_thermal_rating_pass=False,
                  losses_eligible_for_thermal_source_review=snapshot["finite_loss_source_coverage"]["finite_sample_electromagnetic_loss_pass"])
    if selected is None:
        return dict(result, status="NO_TRAINING_CANDIDATE_PASSED_FULL_DOMAIN_SCREEN", fit_diagnostic_pass=False,
                    validation_opened=False, candidate_models={})
    retained = read(freeze_path)
    assert retained["no_holdout_scores_used_or_calculated"] and retained["training_table_canonical_sha256"] == canonical_hash(training_table)
    restored = retained["domain_attempts"][-1]
    assert restored["eligible_from_training"] and all(value["passed"] for value in restored["cell_screens"].values())
    for role in ("map_holdout_angle", "map_holdout_T80", "static_mesh_anchor"):
        check_sources(row["raw_waveform"] for row in roles[role])
    validation = {}
    gate = protocol["fit_diagnostic_gates"]
    for key, model in restored["candidate_models"].items():
        tilt = int(key)
        assert retained["selected_model_sha256"][key] == model["nominal_model_sha256"]
        peak = max(abs(row["Te_Nm"]) for row in training_table if row["tilt_deg"] == tilt)
        fit = {role: metrics(model, [row for row in roles[role] if row["tilt_deg"] == tilt], protocol, peak)
               for role in ("map_train", "map_holdout_angle", "map_holdout_T80")}
        diff = evaluate_H(model, snapshot["static_mesh_anchor_gate"])
        checks = dict(flux_vector=all(row["maximum_flux_vector_relative"] <= gate["flux_vector_max_relative"]
                                     for row in fit.values()),
                      pointwise_torque=all(row["maximum_torque_on_training_peak_normalized"] <=
                                          gate["torque_pointwise_on_motor_native_peak_scale_max_relative"] for row in fit.values()),
                      same_condition_mean=all(fit[role]["maximum_all_angle_mean_torque_relative"] <=
                                              gate["torque_angular_mean_on_same_signed_condition_max_relative"]
                                              for role in ("map_train", "map_holdout_angle")),
                      differential_H=max(row["Frobenius_relative_difference"] for row in diff)
                                     <= gate["anchor_differential_H_frobenius_relative"])
        validation[tilt] = dict(torque_normalization_peak_Nm=peak, model_fit=fit, differential_inductance=diff,
                                diagnostic_gates=checks, passed=all(checks.values()))
    completed = all(row["passed"] for row in validation.values())
    return dict(result, status="NATIVE_MODEL_FIT_DIAGNOSTICS_PASS" if completed else "NATIVE_MODEL_FIT_DIAGNOSTICS_FAIL_RETAINED",
                fit_diagnostic_pass=completed, selected_basis=restored["basis"],
                validation_opened=True, fit_checks=validation, candidate_models=restored["candidate_models"],
                angle_group_scope="V20/V21 cold positive 80A midpoints were held out of field fit only; used for earlier geometry screening.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--setup-audit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    guard()
    assert all(path.resolve().is_relative_to(WORK.resolve()) for path in (args.snapshot, args.setup_audit, args.output))
    snapshot, material, availability = validate_input(args.snapshot, args.setup_audit)
    sources = dict(worker=source(Path(__file__)), snapshot=source(args.snapshot), setup_audit=source(args.setup_audit),
                   geometry=source(GEOMETRY), protocol=source(PROTOCOL),
                   numeric_fit=source(HERE / "g4_fit_native_coenergy_v3.py"),
                   domain_bound=source(HERE / "g4_certify_coenergy_cells_v3.py"))
    if args.preflight_only:
        report = dict(schema="B_G4_NATIVE_FIT_INPUT_PREFLIGHT_V4", utc=utc(), sources=sources,
                      nominal_motor_geometry=material, readiness=availability,
                      eligible_for_fit=all(availability.values()), formal_G4_release=False)
    else:
        report = fit_and_freeze(snapshot, material, availability, sources, args.output)
    write_new(args.output, report)
    print(f"NATIVE_FIT_V4 preflight={args.preflight_only} eligible_or_pass={report.get('eligible_for_fit', report.get('fit_diagnostic_pass'))} {args.output}", flush=True)
    guard()
    if not args.preflight_only and not report["fit_diagnostic_pass"]:
        raise SystemExit(1)
