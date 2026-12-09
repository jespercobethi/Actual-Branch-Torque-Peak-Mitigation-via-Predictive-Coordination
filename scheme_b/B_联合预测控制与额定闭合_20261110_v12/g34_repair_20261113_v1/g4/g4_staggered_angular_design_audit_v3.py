"""Prospective angular identifiability check using coordinates only, with old solved points retained."""
import argparse
import itertools
from pathlib import Path

from g4_fit_native_coenergy_v3 import PROTOCOL, TEMPERATURES, measured_features
import numpy as np

from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources
from g34_common import guard, read, utc


HARMONIC_FAMILIES = (
    dict(name="slot_h48_sparse_Q5", fundamental_q=5, extra_geometric_angular_dd=False, include_h60=False),
    dict(name="slot_h48_sparse_Q7", fundamental_q=7, extra_geometric_angular_dd=True, include_h60=False),
    dict(name="slot_h60_sparse_Q7", fundamental_q=7, extra_geometric_angular_dd=True, include_h60=True),
)


def terms(family):
    settings = []
    for harmonic in (0, 12, 24):
        settings.append((harmonic, 2, family["fundamental_q"]))
    for harmonic in (6, 18, 30):
        settings.append((harmonic, 1, 3))
    for harmonic in (36, 48):
        settings.append((harmonic, 1, 3))
    if family["include_h60"]:
        for harmonic in (42, 54, 60):
            settings.append((harmonic, 0, 3))
    base = {(degree_d, degree_q, harmonic, trig)
            for harmonic, max_d, max_q in settings
            for degree_d, degree_q, trig in itertools.product(range(max_d + 1), range(max_q + 1), ("cos", "sin"))
            if harmonic > 0 or trig == "cos"} - {(0, 0, 0, "cos")}
    if family["extra_geometric_angular_dd"]:
        base.update((2, degree_q, harmonic, trig) for degree_q, harmonic, trig in itertools.product(
            range(3), (36, 48), ("cos", "sin")))
    assert len(base) + 1 <= 256
    return sorted(base)


def define_training(manifest, layout):
    training = [row for row in manifest["static_role_assignments"] if row["role"] == "map_train"]
    memo = set()
    for row in training:
        if row["origin"] == "independently_verified_reuse":
            point = row["point"]
            memo.add((point["id_A"], point["iq_A"], round(point["angle_deg"] * 12 / 20)))
    for row in manifest["static_role_assignments"]:
        if row["role"] != "static_mesh_anchor" or row["mesh_level"] != 1:
            continue
        loc = row["point"]
        if loc["iq_A"] in (-80, 0, 60, 80) and loc["angle_deg"] == 0:
            memo.add((loc["id_A"], loc["iq_A"], 0))
    current_As = sorted({row["point"]["iq_A"] for row in training})
    direct_As = sorted({row["point"]["id_A"] for row in training})
    coords = []
    counts = {"mandatory_old_or_anchor": 0, "new_regular_angle": 0, "new_staggered_angle": 0}
    for direct_idx, q_idx, angle_idx in itertools.product(range(len(direct_As)), range(len(current_As)), range(12)):
        current_d = direct_As[direct_idx]
        current_q = current_As[q_idx]
        old = (current_d, current_q, angle_idx) in memo
        shift = 0
        if not old:
            if layout == "paired_quarter_offsets":
                shift = [0.25, 0.75][(direct_idx + q_idx + angle_idx) % 2]
            elif layout == "cycling_eighth_offsets":
                shift = [0.125, 0.375, 0.625, 0.875][(3 * direct_idx + q_idx + angle_idx) % 4]
            elif layout == "cyclic_quarter_offsets":
                shift = [0.25, 0.75, 0][(2 * direct_idx + q_idx + 2 * angle_idx) % 3]
        key = "mandatory_old_or_anchor" if old else "new_staggered_angle" if shift else "new_regular_angle"
        counts[key] += 1
        coords.append(dict(id_A=current_d, iq_A=current_q, angle_deg=(angle_idx + shift) * 20 / 12,
                           original_12_angle_slot_index=angle_idx, offset_from_slot_steps=shift,
                           preserved_previous_exact_point=old))
    assert len(coords) == 396
    return coords, counts


def design_numbers(coords, basis, protocol):
    placeholder = [dict(row, lambda_dq_Wb=[0, 0], Te_Nm=0) for row in coords]
    matrix, _ = measured_features(placeholder, basis, protocol)
    assert len(matrix) == 396
    q = np.asarray([row["iq_A"] for row in coords])
    all_and_folds = [np.ones(len(matrix), dtype=bool)] + [
        ~np.isin(q, group) for group in protocol["cross_validation_current_folds_A"]]
    reports = []
    for sample in all_and_folds:
        noise = np.asarray([protocol["flux_RMS_scale_Wb"], protocol["flux_RMS_scale_Wb"], protocol["torque_RMS_scale_Nm"]])
        values = (matrix[sample] / noise[None, :, None]).reshape((-1, len(basis)))
        norm = np.linalg.norm(values, axis=0)
        identified = norm > 1e-10
        singular = np.linalg.svd(values[:, identified] / norm[identified], compute_uv=False)
        rank = int(np.count_nonzero(singular > 1e-10 * singular[0]))
        reports.append(dict(training_rows=int(sample.sum()), fit_parameters=len(basis), fitted_rank=rank,
                            missing_rank=len(basis)-rank, zero_columns=int(np.count_nonzero(~identified)),
                            smallest_equilibrated_singular_value=float(singular[-1]),
                            equilibrated_condition=float(singular[0]/singular[-1]) if rank == len(basis) else None))
    return reports


def fresh_holds(coords, temps):
    used = {(row["id_A"], row["iq_A"], round(row["angle_deg"], 10)) for row in coords}
    output = []
    for temperature in temps:
        for current in [-82, 0, 70 if temperature == 20 else 80, 82]:
            for index in range(12):
                angle = (index + 0.5) * 20 / 12
                assert (0, current, round(angle, 10)) not in used
                output.append(dict(temperature_C=temperature, id_A=0, iq_A=current, angle_deg=angle,
                                   independent_staggered_holdout=True))
    return output


def examine(manifest, protocol):
    outcomes = []
    proposals = {}
    for layout in ("regular", "paired_quarter_offsets", "cycling_eighth_offsets", "cyclic_quarter_offsets"):
        coords, counts = define_training(manifest, layout)
        for family in HARMONIC_FAMILIES:
            basis = terms(family)
            numbers = design_numbers(coords, basis, protocol)
            complete_rank = all(not row["missing_rank"] for row in numbers)
            outcomes.append(dict(layout=layout, family=family["name"], total_terms_including_gauge=len(basis)+1,
                                 exact_must_keep_slots=counts["mandatory_old_or_anchor"],
                                 shifted_slots=counts["new_staggered_angle"],
                                 full_and_three_current_holdout_fold_condition=numbers,
                                 full_rank_in_all_training_folds=complete_rank,
                                 worst_equilibrated_condition=max(row["equilibrated_condition"] for row in numbers) if complete_rank else None))
        proposals[layout] = coords
    eligible = [row for row in outcomes if row["layout"] != "regular" and row["full_rank_in_all_training_folds"]]
    assert eligible
    layout_rank = {}
    for row in eligible:
        layout_rank.setdefault(row["layout"], []).append(row["worst_equilibrated_condition"])
    layout_rank = {key: max(value) for key, value in layout_rank.items() if len(value) == len(HARMONIC_FAMILIES)}
    best = min(layout_rank, key=lambda key: (layout_rank[key], key))
    coords = proposals[best]
    holds = fresh_holds(coords, TEMPERATURES)
    assert len(holds) == 96
    return dict(schema="B_G4_STAGGERED_ANGULAR_COORDINATE_RANK_AUDIT_V3",
                role="Prospective coordinates-only design proposal; no native reruns and no automatic release",
                fixed_396_rows_per_motor_temperature=True, preserved_old_training_coordinates_for_both_motor_both_temperatures=True,
                common_training_coordinates_both_temperatures_and_motors=True, all_old_datasets_unchanged=True,
                no_solver_or_motor_outcome_used_in_layout_rank_comparison=True,
                conditional_recommended_layout=best, training_coordinates_each_temperature_and_motor=coords,
                distinct_unopened_angle_holdout_coordinates_each_motor=holds,
                prospective_maximum_absolute_harmonic=60, no_mode_at_24_angle_Nyquist_h72=True,
                known_cold_positive80A_geometry_ring_is_diagnostic_only=True,
                independent_cold_positive70A_keeps_holdout_case_count=True,
                expected_extra_new_cases_from_replacing_prior_known_midpoints=24,
                original_T80_interpolation_holdouts_unchanged=True, family_terms=[dict(**candidate, terms=[
                    list(term) for term in terms(candidate)]) for candidate in HARMONIC_FAMILIES],
                all_layout_rank_trials=outcomes, maximum_native_backend_terms=256, G4_pass=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    guard()
    assert args.output.resolve().is_relative_to(WORK.resolve()) and args.manifest.resolve().is_relative_to(WORK.resolve())
    manifest = read(args.manifest)
    check_sources(manifest["source_manifest"])
    report = examine(manifest, read(PROTOCOL))
    write_new(args.output, dict(utc=utc(), source=source(Path(__file__)),
                               source_manifest=source(args.manifest), fit_method_reference=source(PROTOCOL), **report))
    print(f"ANGULAR_DESIGN_RANK_LAYOUT {report['conditional_recommended_layout']} {args.output}", flush=True)
    guard()
