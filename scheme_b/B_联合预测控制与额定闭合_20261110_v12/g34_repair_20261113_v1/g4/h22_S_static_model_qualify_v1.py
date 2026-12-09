"""Freeze a V20 coenergy model on the 792-point training grid, then score 141 blind points."""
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
    PROTOCOL, TEMPERATURES, canonical_hash, evaluate_H, fit_plane, make_model, measured_features, metrics,
)
from g4_native_queue_runner_v3 import check_sources, previous_attempt, source, static_mesh_gate, write_new
from g4_staggered_close_static_mem_v2 import fit_gate, verify_model_hash
from h22_S_partial_training_diagnostic_v1 import GEOMETRY
from h22_S_static_finish_v1 import GROUP_ANGLE, GROUP_TEMP, HOLD, LOCK, NEW, PLAN, TRAIN


SCORE = NEW / "S_release/h22_S_static_model_holdout_validation.json"


def training_option(family, rows, protocol):
    scales = np.array([protocol["flux_RMS_scale_Wb"]]*2 + [protocol["torque_RMS_scale_Nm"]])
    terms = [tuple(t) for t in family["terms"]]
    option = dict(basis=family["name"], terms=[(0, 0, 0, "cos"), *terms], per_plane={}, folds=[])
    for T in TEMPERATURES:
        plane = [r for r in rows if r["temperature_C"] == T]
        assert len(plane) == 396
        X, y = measured_features(plane, terms, protocol)
        q = np.asarray([r["iq_A"] for r in plane])
        for fold in protocol["cross_validation_current_folds_A"]:
            held = np.isin(q, fold)
            assert int(held.sum()) == 108
            coef, cond = fit_plane(X[~held], y[~held], scales)
            errors = (X[held] @ coef - y[held])/scales
            option["folds"].append(dict(T_C=T, held_Iq_A=fold, n=int(errors.size),
                                        sse=float(np.sum(errors**2)), equilibrated_condition=cond))
        coeff, condition = fit_plane(X, y, scales)
        datum = -sum(float(v) for t, v in zip(terms, coeff, strict=True)
                     if t[0] == t[1] == 0 and t[3] == "cos")
        option["per_plane"][20, T] = dict(coefficients=[datum, *coeff.tolist()], training_condition=condition)
    folds = option["folds"]
    option["training_cv_pooled_RMS"] = float(np.sqrt(sum(r["sse"] for r in folds)/sum(r["n"] for r in folds)))
    return option


def inspect(option, rows, protocol, material, mesh, scale):
    model = make_model(option, 20, protocol, material, source(TRAIN))
    assert verify_model_hash(model)
    domain = certify(model)
    limits = protocol["fit_diagnostic_gates"]
    fit = metrics(model, rows, protocol, scale)
    H = evaluate_H(model, mesh)
    gates = fit_gate(fit, limits, n_rings=66)
    gates.update(whole_current_angle_temperature_domain=domain["passed"],
                 fine_mesh_H=len(H) == 2 and all(r["Frobenius_relative_difference"] <=
                    limits["anchor_differential_H_frobenius_relative"] for r in H))
    card = dict(basis=option["basis"], term_count=len(model["terms"]), folds=option["folds"],
                training_cv_pooled_RMS=option["training_cv_pooled_RMS"], scored_training=fit,
                differential_H=H, full_domain=domain, before_holdout_gates=gates, eligible=all(gates.values()))
    return card, model


def seal():
    guard()
    manifest, actual, protocol = map(read, (PLAN, TRAIN, PROTOCOL))
    assert actual["manifest"] == source(PLAN) and actual["scope"] == "remaining_training"
    assert actual["preregistered_model"] is None and actual["measured_count"] == 792
    assert len(actual["completed_jobs"]) == 37
    check_sources(manifest["source_manifest"] + actual["completed_jobs"])
    pending_holdouts = [j for j in manifest["jobs"] if j["phase"] in (GROUP_ANGLE, GROUP_TEMP)]
    assert all(previous_attempt(j)[0] == "PENDING" for j in pending_holdouts)
    layout_ref = manifest["immutable_grid"]
    coords_ref = manifest["immutable_blind_coordinates"]
    origin = read(coords_ref["path"])["original_manifest"]
    check_sources([layout_ref, coords_ref, origin])
    layout = read(layout_ref["path"])
    rows = actual["measured_rows"]
    expected = {row_key(dict(r, temperature_C=T, tilt_deg=20))
                for r in layout["training_coordinates_each_temperature_and_motor"] for T in TEMPERATURES}
    assert len(rows) == len(expected) == 792 and set(map(row_key, rows)) == expected
    material, = [m["derived"] for m in read(GEOMETRY)["motors"] if m["tilt_deg"] == 20]
    assert {r["design_id"] for r in rows} == {material["design_id"]}
    assert all(r["mesh_level"] == 1 and r["original_native_axis_and_value_exact"] and
               r["finite_static_checks_pass"] and r["H_snapshot_bound"]["coverage_pass"] for r in rows)
    check_sources(r["raw_waveform"] for r in rows)
    mesh = static_mesh_gate(read(origin["path"]))
    V20 = [r for r in mesh["point_checks"] if r["tilt_deg"] == 20]
    assert len(V20) == 4 and all(r["passed"] for r in V20)
    by_name = {}
    families = layout["family_terms"]
    # Register the additional d-axis shape hypothesis before the full native grid exists.
    smooth = [dict(name=f["name"] + "_smooth_d_curvature", terms=[
        t for t in f["terms"] if t[0] < 2 or (t[2] == 0 and t[1] <= 3)]) for f in families]
    scale = max(abs(r["Te_Nm"]) for r in rows)
    scored = []
    for family in families + smooth:
        try:
            option = training_option(family, rows, protocol)
        except ValueError as error:
            scored.append(dict(basis=family["name"], eligible=False, fit_error=str(error)))
            continue
        card, model = inspect(option, rows, protocol, material, mesh, scale)
        scored.append(card)
        by_name[card["basis"]] = model
        print("H22_S_TRAIN792_MODEL_DIAGNOSTIC", card["basis"], card["before_holdout_gates"], flush=True)
    eligible = [r for r in scored if r["eligible"]]
    selection = None
    if eligible:
        limit = min(r["training_cv_pooled_RMS"] for r in eligible)*1.01 + 1e-10
        selection = min((r for r in eligible if r["training_cv_pooled_RMS"] <= limit),
                        key=lambda r:(r["term_count"], r["training_cv_pooled_RMS"], r["basis"]))
    model = None if selection is None else by_name[selection["basis"]]
    ready = model is not None
    write_new(LOCK, dict(schema="B_H22_S_STATIC_NATIVE_MODEL_COEFFICIENT_LOCK_V1", utc=utc(),
        training_finished=source(TRAIN), native_manifest=source(PLAN), frozen_grid=layout_ref,
        fit_protocol=source(PROTOCOL), original_mesh_manifest=origin,
        implementation=[source(p) for p in (Path(__file__), GEOMETRY, HERE/"g4_fit_native_coenergy_v3.py",
            HERE/"g4_certify_coenergy_cells_v3.py", HERE/"g4_staggered_close_static_mem_v2.py")],
        training_rows_sha256=canonical_hash(rows), comparable_torque_peak_Nm=scale,
        original_V20_mesh_comparisons=V20, training_diagnostics=scored, selected=selection,
        numerical_model=model, model_content_sha256=canonical_hash(model) if ready else None,
        ready_for_static_blind_solver=ready, blind_native_outcomes_opened=False,
        release_to_dynamic_plant=False, S_trajectories_run=0, G4_pass=False))
    guard()
    print("H22_S_STATIC_MODEL_SEAL", ready, LOCK, flush=True)
    if not ready:
        raise SystemExit("Training, V20 differential or whole-domain gates failed")


def verify_sealed_model(path):
    lock = read(path)
    assert lock["schema"] == "B_H22_S_STATIC_NATIVE_MODEL_COEFFICIENT_LOCK_V1"
    assert lock["ready_for_static_blind_solver"] and not lock["blind_native_outcomes_opened"]
    assert not lock["release_to_dynamic_plant"]
    assert lock["training_finished"] == source(TRAIN) and lock["native_manifest"] == source(PLAN)
    check_sources(lock["implementation"] + [lock["fit_protocol"], lock["original_mesh_manifest"], lock["frozen_grid"]])
    assert lock["training_rows_sha256"] == canonical_hash(read(TRAIN)["measured_rows"])
    m = lock["numerical_model"]
    assert verify_model_hash(m) and lock["model_content_sha256"] == canonical_hash(m)
    assert m["motor_design_id"] == read(PLAN)["model_design_id"]
    return source(path)


def validate():
    guard()
    frozen_ref = verify_sealed_model(LOCK)
    seal, hold, manifest = map(read, (LOCK, HOLD, PLAN))
    assert hold["preregistered_model"] == frozen_ref and hold["manifest"] == source(PLAN)
    assert hold["signed_input_points_verified"] and hold["measured_count"] == 141 and len(hold["completed_jobs"]) == 18
    check_sources(hold["completed_jobs"])
    rows = hold["measured_rows"]
    check_sources(r["raw_waveform"] for r in rows)
    actual = {row_key(r) for r in rows}
    groups = [j for j in manifest["jobs"] if j["phase"] in (GROUP_ANGLE, GROUP_TEMP)]
    check_sources(j["params"] for j in groups)
    wanted = {row_key(dict(r, tilt_deg=20, temperature_C=j["temperature_C"]))
              for j in groups for r in read(j["params"]["path"])["points"]}
    assert len(actual) == len(rows) == 141 and actual == wanted
    assert set(map(row_key, read(TRAIN)["measured_rows"])).isdisjoint(actual)
    p = read(PROTOCOL)
    m = seal["numerical_model"]
    split = {"held_angles": ([r for r in rows if r["temperature_C"] in (20, 120)], 8),
             "held_T80": ([r for r in rows if r["temperature_C"] == 80], 0)}
    scored = {}
    for role, (r, rings) in split.items():
        score = metrics(m, r, p, seal["comparable_torque_peak_Nm"])
        floors = fit_gate(score, p["fit_diagnostic_gates"], n_rings=rings)
        scored[role] = dict(metrics=score, floors=floors, passed=all(floors.values()))
    qualified = all(row["passed"] for row in scored.values())
    assert verify_sealed_model(LOCK) == frozen_ref
    write_new(SCORE, dict(schema="B_H22_S_STATIC_MAP_BLIND_VALIDATION_V1", utc=utc(),
        law=frozen_ref, native_points=source(HOLD), tested_static=141, tested_holdouts=scored,
        static_map_accepted_inside_original_task_current_domain=qualified,
        rotor_speed_current_thermal_dissipation_map_release=False,
        S_trajectories_run=0, G4_pass=False))
    guard()
    print("H22_S_STATIC_HOLDOUT_SCORE", qualified, SCORE, flush=True)
    if not qualified:
        raise SystemExit("Independent static field gate failed; preserve results")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    m = p.add_mutually_exclusive_group(required=True)
    m.add_argument("--seal", action="store_true")
    m.add_argument("--validate", action="store_true")
    a = p.parse_args()
    if a.seal:
        seal()
    else:
        validate()
