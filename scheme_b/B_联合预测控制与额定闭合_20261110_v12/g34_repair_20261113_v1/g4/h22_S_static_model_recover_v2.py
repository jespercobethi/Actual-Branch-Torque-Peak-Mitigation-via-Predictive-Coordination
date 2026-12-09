"""Recover the H22 static model from qualified temperature endpoint fits."""
import argparse
from pathlib import Path
import re
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_native_queue_runner_v3 import (
    GIB, atomic_snapshot, audit_completed_job, available_to_start, check_sources,
    live_resources, previous_attempt, run as native_run, source, static_mesh_gate, write_new,
)
from g4_native_storage_plan_v3 import footprint
from h22_S_static_finish_v1 import GROUP_ANGLE, GROUP_TEMP, LOCK, NEW, PLAN, TRAIN, row_key, verified_prerequisites
from h22_S_static_model_qualify_v1 import (
    GEOMETRY, PROTOCOL, TEMPERATURES, canonical_hash, fit_gate, inspect, metrics,
    training_option, verify_model_hash,
)


SEALED = NEW / "S_release/h22_S_static_model_endpoints_sealed_v2.json"
HOLDS = NEW / "S_release/h22_S_static_holdout_all141_v2.json"
SCORE = NEW / "S_release/h22_S_static_model_holdout_validation_v2.json"
PROGRESS = NEW / "logs/S_static_holdout_recovery_live_v2.json"
SCHEMA = "B_H22_S_STATIC_TEMPERATURE_ENDPOINT_RECOVERY_V2"


def blind_jobs(plan):
    jobs = [job for job in plan["jobs"] if job["phase"] in (GROUP_ANGLE, GROUP_TEMP)]
    assert len(jobs) == 18 and sum(job["points"] for job in jobs) == 141
    check_sources(job["params"] for job in jobs)
    return jobs


def fit_score(folds):
    return float(np.sqrt(sum(f["sse"] for f in folds) / sum(f["n"] for f in folds)))


def combine_endpoints(options_by_temperature):
    terms = sorted({term for opt in options_by_temperature.values() for term in opt["terms"]})
    assert terms[0] == (0, 0, 0, "cos") and len(terms) <= 256
    coefficients, folds = {}, []
    for T, opt in options_by_temperature.items():
        endpoint = opt["per_plane"][20, T]
        by_term = dict(zip(opt["terms"], endpoint["coefficients"], strict=True))
        combined = [by_term.get(term, 0.0) for term in terms]
        assert [combined[terms.index(term)] for term in opt["terms"]] == endpoint["coefficients"]
        coefficients[20, T] = dict(coefficients=combined, training_condition=endpoint["training_condition"])
        folds += [row for row in opt["folds"] if row["T_C"] == T]
    return dict(basis="temperature_endpoint_selection", terms=terms, per_plane=coefficients,
                folds=folds, training_cv_pooled_RMS=fit_score(folds))


def seal():
    guard()
    v1, actual, native, p = map(read, (LOCK, TRAIN, PLAN, PROTOCOL))
    assert v1["schema"] == "B_H22_S_STATIC_NATIVE_MODEL_COEFFICIENT_LOCK_V1"
    assert not v1["ready_for_static_blind_solver"] and not v1["blind_native_outcomes_opened"]
    assert v1["training_finished"] == source(TRAIN) and v1["native_manifest"] == source(PLAN)
    assert v1["fit_protocol"] == source(PROTOCOL) and actual["measured_count"] == 792
    check_sources(v1["implementation"] +
                  [v1["original_mesh_manifest"], v1["frozen_grid"], native["immutable_blind_coordinates"]])
    check_sources(native["source_manifest"] + actual["completed_jobs"])
    jobs = blind_jobs(native)
    assert all(previous_attempt(job)[0] == "PENDING" for job in jobs)
    rows = actual["measured_rows"]
    assert canonical_hash(rows) == v1["training_rows_sha256"]
    assert len(rows) == 792 and {row["design_id"] for row in rows} == {native["model_design_id"]}
    check_sources(row["raw_waveform"] for row in rows)
    mesh = static_mesh_gate(read(v1["original_mesh_manifest"]["path"]))
    assert [r for r in mesh["point_checks"] if r["tilt_deg"] == 20] == v1["original_V20_mesh_comparisons"]
    assert all(r["passed"] for r in v1["original_V20_mesh_comparisons"])
    material, = [r["derived"] for r in read(GEOMETRY)["motors"] if r["tilt_deg"] == 20]
    families = read(v1["frozen_grid"]["path"])["family_terms"]
    smooth = [dict(name=f["name"] + "_smooth_d_curvature", terms=[
        t for t in f["terms"] if t[0] < 2 or (t[2] == 0 and t[1] <= 3)]) for f in families]
    scale = v1["comparable_torque_peak_Nm"]
    prior_checks = {r["basis"]: r for r in v1["training_diagnostics"]}
    diagnostics = {T: [] for T in TEMPERATURES}
    choices = {}
    h_limit = p["fit_diagnostic_gates"]["anchor_differential_H_frobenius_relative"]
    for f in families + smooth:
        basis = f["name"]
        # Gates and the already-examined M3 anchor are rerun on the original data.
        opt = training_option(f, rows, p)
        card, _ = inspect(opt, rows, p, material, mesh, scale)
        prior = prior_checks[basis]
        assert card["before_holdout_gates"] == prior["before_holdout_gates"]
        assert np.allclose([r["Frobenius_relative_difference"] for r in card["differential_H"]],
                           [r["Frobenius_relative_difference"] for r in prior["differential_H"]],
                           atol=1e-9, rtol=0)
        choices[basis] = opt
        hsev = {r["temperature_C"]: r["Frobenius_relative_difference"] for r in card["differential_H"]}
        for plane in card["full_domain"]["temperature_planes"]:
            T = plane["temperature_C"]
            accuracy = all(card["before_holdout_gates"][k] for k in ("flux", "torque_pointwise", "torque_angular_mean"))
            diagnostics[T].append(dict(family=basis, H_error_relative=hsev[T], term_count=card["term_count"],
                positive=plane["passed"], training_cv_RMS=fit_score([r for r in card["folds"] if r["T_C"] == T]),
                eligible=bool(accuracy and plane["passed"] and hsev[T] <= h_limit)))

    selected = {}
    for T, records in diagnostics.items():
        eligible = [r for r in records if r["eligible"]]
        if eligible:
            near = min(r["training_cv_RMS"] for r in eligible) * 1.01 + 1e-10
            selected[T] = min((r for r in eligible if r["training_cv_RMS"] <= near),
                              key=lambda r: (r["term_count"], r["training_cv_RMS"], r["family"]))
    final_diagnostics, m = None, None
    if len(selected) == len(TEMPERATURES):
        opt = combine_endpoints({T: choices[r["family"]] for T, r in selected.items()})
        final_diagnostics, m = inspect(opt, rows, p, material, mesh, scale)
    ready = bool(final_diagnostics and final_diagnostics["eligible"])
    assert all(previous_attempt(job)[0] == "PENDING" for job in jobs)
    write_new(SEALED, dict(schema=SCHEMA, utc=utc(), retained_failure=source(LOCK), training=source(TRAIN),
        manifest=source(PLAN), fit_protocol=source(PROTOCOL), original_mesh=v1["original_mesh_manifest"],
        frozen_blind_coordinates=native["immutable_blind_coordinates"],
        source_files=[source(x) for x in (Path(__file__), HERE/"h22_S_static_model_qualify_v1.py",
            HERE/"g4_fit_native_coenergy_v3.py", HERE/"g4_certify_coenergy_cells_v3.py")],
        training_rows_sha256=v1["training_rows_sha256"], comparable_torque_peak_Nm=scale,
        endpoint_diagnostics=diagnostics, selected_endpoints=selected, full_model_diagnostics=final_diagnostics,
        numerical_model=m, model_content_sha256=canonical_hash(m), ready_for_blind_native_solve=ready,
        same_thresholds_as_v1=True, previously_observed_M3_reference_used_for_endpoint_eligibility=True,
        untouched_holdout_count=141, blind_native_outcomes_opened=False, release_to_dynamic_plant=False, G4_pass=False))
    guard()
    print("H22_ENDPOINT_RECOVERY", ready, selected, SEALED, flush=True)
    if not ready:
        raise SystemExit("Endpoint or assembled full-domain gate failed")


def sealed_authority():
    q = read(SEALED)
    assert q["schema"] == SCHEMA and q["ready_for_blind_native_solve"] and q["same_thresholds_as_v1"]
    assert not q["blind_native_outcomes_opened"] and not q["release_to_dynamic_plant"]
    check_sources(q["source_files"] + [q[k] for k in ("retained_failure", "training", "manifest", "fit_protocol",
                  "original_mesh", "frozen_blind_coordinates")])
    model = q["numerical_model"]
    assert verify_model_hash(model) and canonical_hash(model) == q["model_content_sha256"]
    assert q["full_model_diagnostics"]["eligible"] and verify_model_hash(model)
    assert model["motor_design_id"] == read(PLAN)["model_design_id"]
    return source(SEALED), q


def solve_blind(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    assert not HOLDS.exists()
    verified_prerequisites()
    authority, lock = sealed_authority()
    native = read(PLAN)
    check_sources(native["source_manifest"] + native["independently_reused_sources"])
    jobs = blind_jobs(native)
    trained = read(TRAIN)["measured_rows"]
    assert canonical_hash(trained) == lock["training_rows_sha256"]
    seen = {row_key(r) for r in trained}
    collected, receipts = {}, []
    baseline = live_resources()
    for job in jobs:
        label = job["label"]
        snapshot = dict(utc=utc(), scheduled_jobs=len(jobs), completed_jobs=len(receipts),
                        verified_points=len(collected), planned_points=141)
        atomic_snapshot(PROGRESS, dict(snapshot, status="running", active_label=label))
        try:
            status = previous_attempt(job)[0]
            if status == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                if footprint(NEW)["rounded_4KiB_bytes"] + .11*GIB > native["storage_projection"]["new_location_cap_bytes"]:
                    raise RuntimeError("H22 measured-footprint allowance reached")
                native_run(PLAN, tag+"_"+label, [job["group"]], workers=1, max_new=1)
            assert previous_attempt(job)[0] == "COMPLETED", label
            observed = audit_completed_job(job)
            setup = check_project(job)
            assert observed["passed"] and len(observed["rows"]) == job["points"] == len(setup["native_profiles"])
            for row in observed["rows"]:
                k = row_key(row)
                assert k not in seen and k not in collected and row["design_id"] == native["model_design_id"]
                collected[k] = row
            packet = NEW / "S_release" / "static_completion_readbacks" / f"{label}_v2.json"
            content = dict(input=job["params"], native_setup=setup, measured_rows=observed["rows"],
                           frozen_model=authority, formal_S_release=False)
            if packet.exists():
                assert read(packet) == content
            else:
                write_new(packet, content)
            receipts.append(source(packet))
        except (Exception, SystemExit) as exc:
            atomic_snapshot(PROGRESS, dict(snapshot, status="stopped_with_evidence_preserved",
                                          blocked_at=label, error=repr(exc)))
            raise
    assert len(collected) == 141 and len(receipts) == 18
    write_new(HOLDS, dict(utc=utc(), preregistered_model=authority, manifest=source(PLAN), measured_count=141,
                         completed_jobs=receipts, measured_rows=list(collected.values()), G4_pass=False))
    atomic_snapshot(PROGRESS, dict(utc=utc(), status="native_points_complete", completed_jobs=18, scheduled_jobs=18,
                                   verified_points=141, planned_points=141, evidence=source(HOLDS)))
    guard()
    print("H22_V2_BLIND_NATIVE_READBACKS_COMPLETE", HOLDS, flush=True)


def validate():
    guard()
    authority, lock = sealed_authority()
    data = read(HOLDS)
    assert data["preregistered_model"] == authority and data["manifest"] == source(PLAN)
    assert len(data["completed_jobs"]) == 18 and data["measured_count"] == 141
    rows = data["measured_rows"]
    check_sources(data["completed_jobs"] + [row["raw_waveform"] for row in rows])
    expected = {row_key(dict(r, tilt_deg=20, temperature_C=j["temperature_C"]))
                for j in blind_jobs(read(PLAN)) for r in read(j["params"]["path"])["points"]}
    assert len(rows) == len(expected) == 141 and set(map(row_key, rows)) == expected
    assert expected.isdisjoint(map(row_key, read(TRAIN)["measured_rows"]))
    p = read(PROTOCOL)
    results = {}
    for name, temperatures, count, rings in (("held_angles", TEMPERATURES, 96, 8), ("held_T80", (80,), 45, 0)):
        section = [r for r in rows if r["temperature_C"] in temperatures]
        assert len(section) == count
        values = metrics(lock["numerical_model"], section, p, lock["comparable_torque_peak_Nm"])
        gates = fit_gate(values, p["fit_diagnostic_gates"], rings)
        results[name] = dict(metrics=values, floors=gates, passed=all(gates.values()))
    passed = all(r["passed"] for r in results.values())
    assert sealed_authority()[0] == authority
    write_new(SCORE, dict(schema="B_H22_S_STATIC_MAP_BLIND_VALIDATION_V2", utc=utc(), law=authority,
        native_points=source(HOLDS), tested_static=141, tested_holdouts=results,
        static_map_accepted_inside_original_task_current_domain=passed,
        rotor_speed_current_thermal_dissipation_map_release=False, S_trajectories_run=0, G4_pass=False))
    atomic_snapshot(PROGRESS, dict(utc=utc(), status="blind_validation_passed" if passed else "blind_validation_failed",
                                   completed_jobs=18, scheduled_jobs=18, verified_points=141, evidence=source(SCORE)))
    guard()
    print("H22_V2_BLIND_SCORE", passed, SCORE, flush=True)
    if not passed:
        raise SystemExit("Independent static gates failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--seal", action="store_true")
    mode.add_argument("--solve")
    mode.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.seal:
        seal()
    elif args.solve:
        solve_blind(args.solve)
    else:
        validate()
