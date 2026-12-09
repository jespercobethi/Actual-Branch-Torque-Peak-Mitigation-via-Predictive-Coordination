"""Read completed queue results into audited field and thermal source tables."""
import argparse
import itertools
from pathlib import Path

from g4_native_evidence_v3 import source, write_new
from g4_native_queue_plan_v3 import WORK, point_key
from g4_native_queue_runner_v3 import (
    audit_completed_job, check_sources, previous_attempt, relative_vector, static_mesh_gate,
)
from g34_common import guard, read, utc


COMPONENTS = ("stator_core_W", "rotor_core_W", "PM_eddy_W")


def difference(left, right):
    loss = {key: relative_vector(left["samples"][key]["mean"], right["samples"][key]["mean"], 1e-4)
            for key in COMPONENTS}
    flux = relative_vector(left["flux_mean_dq_Wb"], right["flux_mean_dq_Wb"], 1e-6)
    torque = relative_vector(left["samples"]["native_moving_torque_Nm"]["mean"],
                             right["samples"]["native_moving_torque_Nm"]["mean"], 1.0)
    return dict(left=left["label"], right=right["label"], loss_mean_relative=loss,
                lambda_dq_mean_relative=flux, moving_torque_mean_relative=torque,
                converged=bool(max(loss.values()) <= 0.05 and flux <= 0.02 and torque <= 0.02))


def loss_coverage(loss_rows, motors):
    lookup = {(row["tilt_deg"], row["temperature_C"], row["rpm"], row["iq_A"], row["time_step_s"],
               row["mesh"]["steel_mm"], row["mesh"]["gap_mm"]): row for row in loss_rows}
    assert len(lookup) == len(loss_rows)
    time_pairs = []
    mesh_pairs = []
    missing = []
    for tilt, temperature, rpm, current in itertools.product(motors, [20, 120], [-500, 500], [0, 82]):
        case = (tilt, temperature, rpm, current)
        coarse = lookup.get((*case, 0.0001, 5, 0.5))
        fine = lookup.get((*case, 0.00005, 5, 0.5))
        if not coarse or not fine:
            missing.append(dict(kind="timesteps", tilt_deg=tilt, temperature_C=temperature, rpm=rpm, iq_A=current))
            continue
        time_pairs.append(difference(coarse, fine))
    for tilt, temperature in itertools.product(motors, [20, 120]):
        case = (tilt, temperature, 500, 82, 0.00005)
        fine = lookup.get((*case, 2, 0.2))
        for steel, gap in [(5, 0.5), (3, 0.33)]:
            coarse = lookup.get((*case, steel, gap))
            if not coarse or not fine:
                missing.append(dict(kind="mesh_anchor", tilt_deg=tilt, temperature_C=temperature, compared_mesh=[steel, gap]))
                continue
            mesh_pairs.append(difference(coarse, fine))
    accepted = all(row["finite_case_numeric_pass"] and (
        row["H_snapshot_bound"]["coverage_pass"] or not row["H_snapshot_bound"]["present"] and row["time_step_s"] == 0.0001)
        for row in loss_rows)
    complete = not missing and len(time_pairs) == 16 and len(mesh_pairs) == 8
    converged = complete and accepted and all(row["converged"] for row in time_pairs + mesh_pairs)
    envelopes = []
    for tilt in motors:
        rows = [row for row in loss_rows if row["tilt_deg"] == tilt and row["finite_case_numeric_pass"]]
        if rows:
            envelopes.append(dict(tilt_deg=tilt, numeric_complete_sources=len(rows),
                                  native_sampled_component_peak_W={key: max(row["samples"][key]["maximum"] for row in rows)
                                                                  for key in COMPONENTS},
                                  suitable_for_finite_sample_source_review=converged,
                                  physical_continuous_envelope_identified=False))
    return dict(required_endpoint_matrix_complete=complete, finite_sample_electromagnetic_loss_pass=converged,
                missing=missing, matched_angle_time_pairs=time_pairs, spatial_anchor_pairs=mesh_pairs,
                component_peak_observations=envelopes,
                scope="Finite prescribed sinusoidal-current q0/q82 endpoint samples. Same model and stored extrema only. "
                      "No identification of physical bounds across arbitrary current phase, reversed q, duty or cooling.")


def main(manifest_path, output):
    guard()
    assert manifest_path.resolve().is_relative_to(WORK.resolve()) and output.resolve().is_relative_to(WORK.resolve())
    manifest = read(manifest_path)
    assert manifest["schema"] == "B_G4_NATIVE_RESUMABLE_QUEUE_V3"
    check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
    checked = {}
    loss_rows = []
    artifacts = []
    status = []
    for job in manifest["jobs"]:
        complete, receipt = previous_attempt(job)
        entry = dict(label=job["label"], status=complete, group=job["group"], receipt=receipt)
        if complete == "COMPLETED":
            check_sources([job["params"], job["watchdog"]])
            audit = audit_completed_job(job)
            checked[job["label"]] = audit
            entry["pass"] = audit["passed"]
            artifacts.extend(receipt.values())
            if job["kind"] == "loss":
                loss_rows.append(audit["loss"])
        status.append(entry)
    static = {"map_train": [], "map_holdout_angle": [], "map_holdout_T80": [], "static_mesh_anchor": []}
    missing_static = {role: 0 for role in static}
    bad_static = []
    for ref in manifest["static_role_assignments"]:
        role = ref["role"]
        if ref["origin"] == "independently_verified_reuse":
            row = manifest["independently_reused_rows"][ref["reuse_index"]]
            check_sources([row["raw_waveform"]])
        elif ref["label"] not in checked:
            missing_static[role] += 1
            continue
        else:
            row = checked[ref["label"]]["rows"][ref["point_index"]]
        assert point_key(row["tilt_deg"], row["temperature_C"], row["mesh_level"], row) == point_key(
            ref["tilt_deg"], ref["temperature_C"], ref["mesh_level"], ref["point"])
        if not row["finite_static_checks_pass"] or not row["H_snapshot_bound"]["coverage_pass"]:
            bad_static.append(dict(role=role, source=row["source_report"], point=ref["point"]))
        static[role].append(row)
    spatial = static_mesh_gate(manifest)
    report = dict(schema="B_G4_NATIVE_QUEUE_SNAPSHOT_V3", utc=utc(), manifest=source(manifest_path),
                  collector=source(Path(__file__)), complete_job_count=len(checked), total_job_count=len(status),
                  jobs=status, checked_native_sources=artifacts, measured_static_roles=static,
                  static_role_counts={role: len(rows) for role, rows in static.items()},
                  missing_static_roles=missing_static, static_failed_points=bad_static,
                  static_mesh_anchor_gate=spatial, static_training_inputs_eligible=spatial["passed"]
                  and not any(missing_static.values()) and not bad_static,
                  finite_native_loss_samples=loss_rows, finite_loss_source_coverage=loss_coverage(loss_rows, manifest["motors"]),
                  scalar_coenergy_map_accepted=False, formal_G4_tasks_generated=0, G4_pass=False,
                  conditional_thermal_release=False, real_thermal_rating_pass=False)
    write_new(output, report)
    print(f"NATIVE_SNAPSHOT completed={len(checked)}/{len(status)} static={report['static_role_counts']} "
          f"rotating_sources={len(loss_rows)} {output}", flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.manifest, args.output)
