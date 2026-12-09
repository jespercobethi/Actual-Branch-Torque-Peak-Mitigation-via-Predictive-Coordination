"""Measure the fit limitations of the available native V20 training points."""
import argparse
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_certify_coenergy_cells_v3 import certify
from g4_collect_staggered_training_v1 import row_key
from g4_fit_native_coenergy_v3 import (
    PROTOCOL, TEMPERATURES, evaluate_H, fit_plane, make_model, measured_features, metrics,
)
from g4_native_queue_runner_v3 import check_sources, source, static_mesh_gate, write_new
from h22_fullsuite_new_location_v1 import NEW
from h22_S_v20_training_gap_batch_v1 import BATCH_RESULT, MANIFEST
from h22_S_v20_verified_field_coverage_v1 import COLD, SNAPSHOT


GEOMETRY = HERE / "g4_independent_candidate_protocol_v3.json"


def inspect_family(family, training, protocol, geometry, reference, mesh):
    terms = [tuple(term) for term in family["terms"]]
    scales = np.asarray([protocol["flux_RMS_scale_Wb"]] * 2 + [protocol["torque_RMS_scale_Nm"]])
    candidate = dict(basis=family["name"], terms=[(0, 0, 0, "cos"), *terms], per_plane={})
    folds = []
    for T in TEMPERATURES:
        rows = [r for r in training if r["temperature_C"] == T]
        f, measurements = measured_features(rows, terms, protocol)
        values = np.asarray([r["iq_A"] for r in rows])
        weights, condition = fit_plane(f, measurements, scales)
        datum = -sum(float(w) for term, w in zip(terms, weights, strict=True)
                     if term[0] == term[1] == 0 and term[3] == "cos")
        candidate["per_plane"][20, T] = dict(coefficients=[datum, *weights.tolist()], training_condition=condition)
        for current in protocol["cross_validation_current_folds_A"]:
            excluded = np.isin(values, current)
            record = dict(T_C=T, held_current_A=current, n_fit_rows=int((~excluded).sum()),
                          n_scored_rows=int(excluded.sum()))
            try:
                coeff, fit_condition = fit_plane(f[~excluded], measurements[~excluded], scales)
                assert np.any(excluded)
                error = f[excluded] @ coeff - measurements[excluded]
                record.update(condition=fit_condition, fit_identified=True,
                              torque_peak_error_Nm=float(np.max(np.abs(error[:, 2]))),
                              axis_weighted_sse=float(np.sum((error/scales) ** 2)), scalar_values=error.size)
            except ValueError as error:
                record.update(fit_identified=False, failure=str(error))
            folds.append(record)
    model = make_model(candidate, 20, protocol, geometry, reference)
    result = metrics(model, training, protocol, max(abs(r["Te_Nm"]) for r in training))
    independent_H = evaluate_H(model, mesh)
    domain = certify(model)
    limits = protocol["fit_diagnostic_gates"]
    rings = result["maximum_all_angle_mean_torque_relative"]
    gates = dict(flux=result["maximum_flux_vector_relative"] <= limits["flux_vector_max_relative"],
                 torque=result["maximum_torque_on_training_peak_normalized"] <=
                    limits["torque_pointwise_on_motor_native_peak_scale_max_relative"],
                 available_complete_rings=rings is not None and
                    rings <= limits["torque_angular_mean_on_same_signed_condition_max_relative"],
                 differential_H=len(independent_H) == 2 and
                    all(r["Frobenius_relative_difference"] <= limits["anchor_differential_H_frobenius_relative"]
                        for r in independent_H),
                 domain=domain["passed"], all_current_training_folds_identified=all(r["fit_identified"] for r in folds))
    print("H22_S_PARTIAL_FAMILY", family["name"], gates, flush=True)
    return dict(family=family["name"], term_count=len(terms)+1, gates_applied_only_as_diagnostics=gates,
                endpoint_full_fit_condition={T: r["training_condition"] for (_, T), r in candidate["per_plane"].items()},
                current_group_training_cross_checks=folds, training_fit_metrics=result,
                incremental_H_readback_comparison=independent_H, whole_domain_screen=domain)


def run(after_first_batch):
    guard()
    training_path = BATCH_RESULT if after_first_batch else SNAPSHOT
    manifest = read(COLD)
    protocol = read(PROTOCOL)
    frozen = read(manifest["freeze_plan"]["path"])
    layout = read(frozen["prior_coordinate_rank_proposal"]["path"])
    check_sources([manifest["freeze_plan"], frozen["prior_coordinate_rank_proposal"], frozen["original_manifest"]])
    snapshot = read(training_path)
    if after_first_batch:
        assert snapshot["manifest"] == source(MANIFEST) and not snapshot["blind_outcomes_read"]
        check_sources(snapshot["new_native_receipts"])
    else:
        assert not snapshot["old_blind_holdout_outputs_opened"]
        check_sources(snapshot["loaded_sources"])
    rows = snapshot["measured_table"]
    assert len(rows) == len(set(map(row_key, rows))) == (500 if after_first_batch else 452)
    assert all(r["tilt_deg"] == 20 and r["mesh_level"] == 1 and r["finite_static_checks_pass"] and
               r["H_snapshot_bound"]["coverage_pass"] for r in rows)
    check_sources(r["raw_waveform"] for r in rows)
    geometry, = [r["derived"] for r in read(GEOMETRY)["motors"] if r["tilt_deg"] == 20]
    assert {r["design_id"] for r in rows} == {geometry["design_id"]}
    # This only reuses the original retained M1/M3 derivative anchors.
    # The complete old two-motor static anchor gate remains separate.
    mesh = static_mesh_gate(read(frozen["original_manifest"]["path"]))
    reference = source(training_path)
    reports = [inspect_family(f, rows, protocol, geometry, reference, mesh) for f in layout["family_terms"]]
    result = NEW / f"S_release/h22_S_partial_training_diagnostic_{len(rows)}.json"
    write_new(result, dict(schema="B_H22_S_PARTIAL_NATIVE_TRAINING_DIAGNOSTIC_V1", utc=utc(),
        source_snapshot=reference, protocols=[source(PROTOCOL), source(GEOMETRY), frozen["original_manifest"],
            frozen["prior_coordinate_rank_proposal"], source(Path(__file__))], measured_count=len(rows),
        counts_by_endpoint_C={T: sum(r["temperature_C"] == T for r in rows) for T in TEMPERATURES},
        findings=reports, outputs_are_diagnostics_only=True, model_released=False,
        independent_holdouts_opened=False, S_trajectories_run=0, G4_pass=False))
    guard()
    print("H22_S_REAL_NATIVE_PARTIAL_FIT_DIAGNOSTIC", result, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--after-first-batch", action="store_true")
    run(cli.parse_args().after_first_batch)
