"""Freeze native jobs and independently bind every genuinely reusable static point."""
import argparse
import itertools
import math
from pathlib import Path
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import D34, G2, R34, W34, guard, read, sha, utc
from g4_native_evidence_v3 import raw_columns, rotor_frame, source, verify_saved_H, write_new


HERE = Path(__file__).resolve().parent
WORK = W34 / "g4"
MAP_PROTOCOL = HERE / "g4_recovery_signed_map_protocol_v2.json"
LOSS_PROTOCOL = HERE / "g4_signed500_protocol_v1.json"
SELECTION = R34 / "g4_candidate_selection_after24_v2.json"
AXIS_FILE = G2 / "frozen_dq_axis_AH.json"
MESH_LEVELS = [(5, 0.5), (3, 0.33), (2, 0.2)]
STATIC_ANCHORS = [
    (-2, 60, 0), (2, 60, 0), (0, 58, 0), (0, 62, 0),
    (0, -80, 0), (0, 0, 0), (0, 80, 0), (0, 82, 20 * 7 / 24),
]


def point_key(tilt, temperature, mesh, point):
    return tilt, temperature, mesh, *(round(point[key], 10) for key in ("id_A", "iq_A", "angle_deg"))


def point(id_A, iq_A, angle_deg):
    return dict(id_A=id_A, iq_A=iq_A, angle_deg=angle_deg)


def static_row(original, source_path, mesh_index, csv_path=None, verify_project=None):
    project = Path(original["native_project"])
    if verify_project is not None:
        assert sha(project) == verify_project, project
    assert project.exists() and project.resolve().is_relative_to(WORK.resolve())
    raw = Path(csv_path or original.get("waveform_csv", project.parent / original["setup"] / "native_waveforms.csv"))
    columns = raw_columns(raw, original["native_axes"], np.array([0, 0.000125]))
    if "waveform_sha256" in original:
        assert sha(raw) == original["waveform_sha256"], raw
    phase = read(AXIS_FILE)["axis_d"]
    position = next(name for name in columns if name.endswith(".Position"))
    torque = next(name for name in columns if name.endswith(".Torque"))
    theta = 3 * columns[position] + math.atan2(phase[1], phase[0])
    current = rotor_frame(columns, "InputCurrent", theta)
    flux = rotor_frame(columns, "FluxLinkage", theta)
    assert np.max(np.abs(current.T - np.asarray(original["current_dq_A"]))) < 1e-12
    assert np.max(np.abs(flux.T - np.asarray(original["lambda_dq_Wb"]))) < 1e-12
    assert np.array_equal(columns[torque], np.asarray(original["torque_Nm"]))
    assert np.max(np.abs(current - np.array([[original["id_A"]], [original["iq_A"]]]))) < 0.001
    assert np.max(np.abs(columns[position] - math.radians(original["angle_deg"]))) <= 1e-8
    binding = verify_saved_H(original["saved_snapshot_H_sufficient_bound"])
    flux_change = float(np.linalg.norm(flux[:, -1] - flux[:, 0]) / max(np.linalg.norm(flux[:, 0]), 1e-9))
    torque_change = abs(columns[torque][1] - columns[torque][0]) / max(abs(columns[torque][0]), 1.0)
    static_checks = np.max(np.abs(columns["SolidLoss"])) <= 0.01 and flux_change <= 0.02 and torque_change <= 0.02
    assert static_checks == original["finite_static_checks_pass"]
    return dict(**{name: original[name] for name in ["tilt_deg", "temperature_C", "id_A", "iq_A", "angle_deg", "design_id"]},
                mesh_level=mesh_index, lambda_dq_Wb=flux[:, -1].tolist(), Te_Nm=float(columns[torque][-1]),
                finite_static_checks_pass=bool(static_checks), H_snapshot_bound=binding,
                original_native_axis_and_value_exact=True, native_project=str(project), raw_waveform=source(raw),
                source_report=str(source_path), source_setup=original["setup"])


def reusable_points(motors):
    rows = {}
    sources = {}

    def add(row):
        key = point_key(row["tilt_deg"], row["temperature_C"], row["mesh_level"], row)
        assert row["finite_static_checks_pass"] and row["H_snapshot_bound"]["coverage_pass"], key
        rows.setdefault(key, row)

    prior_path = R34 / "g4_validated_reuse_v2.json"
    prior = read(prior_path)
    assert prior["status"] == "PASS342_OLD_POINTS_RAW_NATIVE_AXES_DQ_AND_H_HASHES" and prior["completed"] == 342
    sources[str(prior_path)] = source(prior_path)
    for group in prior["groups"]:
        assert sha(group["source"]) == group["source_sha256"]
        assert sha(group["native_project"]) == group["native_project_sha256"]
        sources[group["source"]] = source(Path(group["source"]))
    for entry in prior["validated_rows"]:
        assert sha(entry["waveform_csv"]) == entry["waveform_sha256"]
        add(static_row(entry["old_row"], entry["source_report"], 1, entry["waveform_csv"]))
    assert len(rows) == 342
    candidates_path = R34 / "g4_candidate_periodic_v1.json"
    candidates = read(candidates_path)
    sources[str(candidates_path)] = source(candidates_path)
    for summary in candidates["motors"]:
        if summary["tilt_deg"] in motors:
            assert summary["old_variation_native_hashes_exact"]
            assert sha(summary["project"]) == summary["project_sha256"]
    for row in candidates["points"]:
        if row["tilt_deg"] in motors:
            assert row["mesh_level"] == 1 and row["steel_mesh_mm"] == 5 and row["airgap_mesh_mm"] == 0.5
            add(static_row(row, candidates_path, 1))
    shard_labels = [f"g4_probe_ref_T{temperature}_p171_v2" for temperature in (20, 120)]
    shard_labels += [f"g4_c24_V{tilt}_b{block:02d}_v2" for tilt in motors for block in range(2)]
    for label in shard_labels:
        result_path = WORK / "native_chunks_v2" / label / "worker_result.json"
        receipt_path = WORK / "chunk_control_v2" / label / "watchdog_result.json"
        result = read(result_path)
        receipt = read(receipt_path)
        assert receipt["complete"] and receipt["actual_exit_code"] == 0 and result["old_variation_hashes_exact"]
        assert sha(receipt["log"]) == receipt["log_sha256"] and sha(result["project"]) == result["project_sha256"]
        sources[str(result_path)] = source(result_path)
        sources[str(receipt_path)] = source(receipt_path)
        for row in result["points"]:
            assert row["steel_mm"] == 5 and row["gap_mm"] == 0.5
            add(static_row(row, result_path, 1))
    return rows, list(sources.values())


def source_code():
    materials = Path("E:/B_G2_em_20261113_v1/materials")
    return [
        Path(__file__), D34 / "g34_common.py", D34 / "run_g34_noC.ps1", MAP_PROTOCOL, LOSS_PROTOCOL,
        SELECTION, AXIS_FILE, D34 / "g4_experiment_protocol_root_v2.json", G2 / "geometric_export_AH.json",
        *[HERE / name for name in (
            "g4_native_evidence_v3.py", "g4_native_queue_runner_v3.py", "g4_chunk_watchdog_v2.py",
            "g4_chunk_worker_v2.py", "g4_loss_watchdog_v1.py", "g4_rotating_loss_worker_v1.py",
            "g4_loss_watchdog_v2.py", "g4_rotating_loss_worker_v2.py",
            "g4_independent_candidate_protocol_v3.json", "g4_sector_motion_builder.py",
            "g4_sector_sampling.py", "g4_sector_sampling_singlecore_v1.py", "g4_sector_static_snapshot.py",
            "g4_candidate_periodic_v1.py", "g4_native.py", "g4_geometry_snapshot.py",
        )],
        *[materials / name for name in ("N38AH_20C.json", "N38AH_80C.json", "N38AH_120C.json", "DW465_50_source.json")],
    ]


def main(output):
    guard()
    assert output.resolve().is_relative_to(WORK.resolve()) and not output.exists()
    chosen = read(SELECTION)
    assert chosen["status"] == "SELECTED_BY_FROZEN_INDEPENDENT24ANGLE_RULE"
    assert chosen["selected_tilt_deg"] == 21
    motors = [20, chosen["selected_tilt_deg"]]
    map_spec = read(MAP_PROTOCOL)
    loss_spec = read(LOSS_PROTOCOL)
    assert loss_spec["spatial_levels_mm"] == [list(mesh) for mesh in MESH_LEVELS]
    assert map_spec["map_angle_count"] == 12 and map_spec["max_points_per_native_project"] == 8
    reused, reused_sources = reusable_points(motors)
    job_folder = output.parent / (output.stem + "_jobs")
    job_folder.mkdir(parents=True, exist_ok=False)
    jobs = []
    role_assignments = []
    available = {key: dict(origin="independently_verified_reuse", reuse_index=index) for index, key in enumerate(reused)}
    endpoint_keys = set()
    samples_of_role = Counter()

    def add_job(group, kind, job_path, job, native_version=2):
        if job_path is None:
            job_path = job_folder / (job["label"] + ".json")
            write_new(job_path, job)
        else:
            assert read(job_path) == job
        prefix, control, watchdog = ("native_chunks_v2", "chunk_control_v2", "g4_chunk_watchdog_v2.py") if kind == "static" else (
            f"native_loss_v{native_version}", f"loss_control_v{native_version}", f"g4_loss_watchdog_v{native_version}.py")
        jobs.append(dict(group=group, kind=kind, label=job["label"], params=source(job_path),
                         watchdog=source(HERE / watchdog),
                         native_result=str(WORK / prefix / job["label"] / "worker_result.json"),
                         watchdog_result=str(WORK / control / job["label"] / "watchdog_result.json"),
                         tilt_deg=job["tilt_deg"], temperature_C=job["temperature_C"], points=len(job["points"]),
                         mesh_level=MESH_LEVELS.index((job["steel_mm"], job["gap_mm"])) + 1))

    def static_job_block(group, tilt, temperature, mesh_index, physical_points):
        steel, gap = MESH_LEVELS[mesh_index - 1]
        needed = []
        for details in physical_points:
            key = point_key(tilt, temperature, mesh_index, details)
            samples_of_role[group] += 1
            if key not in available:
                needed.append((key, details))
                available[key] = None
        for block, start in enumerate(range(0, len(needed), map_spec["max_points_per_native_project"])):
            pairs = needed[start:start + map_spec["max_points_per_native_project"]]
            label = f"g4_nq3_{group}_V{tilt}_T{temperature}_M{mesh_index}_b{block:03d}"
            add_job(group, "static", None, dict(label=label, tilt_deg=tilt, temperature_C=temperature,
                    points=[details for _, details in pairs], steel_mm=steel, gap_mm=gap,
                    purpose=group, field_contract_sha256=sha(MAP_PROTOCOL), native_cores=1))
            for index, (key, _) in enumerate(pairs):
                available[key] = dict(origin="new_scheduled_native_solve", label=label, point_index=index)
        for details in physical_points:
            key = point_key(tilt, temperature, mesh_index, details)
            role_assignments.append(dict(role=group, tilt_deg=tilt, temperature_C=temperature,
                                         mesh_level=mesh_index, point=details, **available[key]))

    def loss_job(group, tilt, temperature, rpm, current, time_step, mesh_index):
        key = (tilt, temperature, rpm, current, time_step, mesh_index)
        if key in endpoint_keys:
            return
        endpoint_keys.add(key)
        steel, gap = MESH_LEVELS[mesh_index - 1]
        samples_of_role[group] += 1
        path = None
        version = 2
        if temperature == 120 and rpm == 500 and current == 82 and mesh_index == 1 and time_step in (0.0001, 0.00005):
            version = 1 if time_step == 0.0001 else 2
            label = f"g4_loss_V{tilt}_T120_Q82_P500_dt{round(time_step * 1e6)}_M1_v{version}"
            path = HERE / f"loss_jobs_v{version}" / (label + ".json")
            job = read(path)
            assert job["points"] == [dict(id_A=0, iq_A=82, rpm=500)] and job["dt_s"] == time_step
        else:
            sign_code = "P" if rpm > 0 else "N"
            label = f"g4_nq3_loss_V{tilt}_T{temperature}_Q{current}_{sign_code}{abs(rpm)}_dt{round(time_step * 1e6)}_M{mesh_index}"
            job = dict(label=label, tilt_deg=tilt, temperature_C=temperature,
                       points=[dict(id_A=0, iq_A=current, rpm=rpm)], dt_s=time_step, steel_mm=steel, gap_mm=gap,
                       purpose=group, protocol_sha256=sha(LOSS_PROTOCOL), native_cores=1)
        add_job(group, "loss", path, job, version)

    for tilt in motors:
        for step in loss_spec["temporal_levels_s"][:2]:
            loss_job("loss_temporal_anchor", tilt, 120, 500, 82, step, 1)
    for tilt, temperature, mesh_index in itertools.product(motors, map_spec["map_temperatures_C"], range(1, 4)):
        static_job_block("static_mesh_anchor", tilt, temperature, mesh_index, [point(*values) for values in STATIC_ANCHORS])
    for tilt, temperature in itertools.product(motors, map_spec["map_temperatures_C"]):
        training = [point(id_A, iq_A, angle_index * 20 / 12) for id_A, iq_A, angle_index in
                    itertools.product(map_spec["map_Id_A"], map_spec["map_Iq_A"], range(12))]
        static_job_block("map_train", tilt, temperature, 1, training)
        angular_validation = [point(0, iq_A, (angle_index + 0.5) * 20 / 12)
                              for iq_A, angle_index in itertools.product([-82, 0, 80, 82], range(12))]
        static_job_block("map_holdout_angle", tilt, temperature, 1, angular_validation)
    for tilt in motors:
        temperature_validation = [point(id_A, iq_A, angle) for id_A, iq_A, angle in itertools.product(
            [-1.25, 0, 1.25], [-70, -31, 0, 33, 70], [1.25, 7.083333333333333, 12.916666666666666])]
        static_job_block("map_holdout_T80", tilt, 80, 1, temperature_validation)
    for step, group in zip(loss_spec["temporal_levels_s"][:2], ["loss_corner_coarse", "loss_corner_fine"]):
        for tilt, temperature, rpm, current in itertools.product(
                motors, [120, 20], [500, -500], [82, 0]):
            loss_job(group, tilt, temperature, rpm, current, step, 1)
    for tilt, temperature, mesh in itertools.product(motors, [120, 20], [2, 3]):
        loss_job("loss_mesh_anchor", tilt, temperature, 500, 82, 0.00005, mesh)
    assert samples_of_role["map_train"] == map_spec["map_points_per_motor"] * len(motors)
    assert len(endpoint_keys) == 40 and len({job["label"] for job in jobs}) == len(jobs)
    assert not any(job["points"] > 8 for job in jobs)
    source_manifest = [source(path) for path in source_code()]
    row = dict(schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), motors=motors, source_manifest=source_manifest,
               independently_reused_sources=reused_sources, independently_reused_rows=list(reused.values()),
               jobs=jobs, static_role_assignments=role_assignments, total_role_samples=samples_of_role,
               assumptions=dict(angles="12 training samples per 20-degree mechanical period, midpoints excluded from fit",
                   static_mesh_qualification="Pass three mesh anchor checks before running coarse map training",
                   thermal_loss_scope="Native finite sample source envelope only; no physical bound outside named model",
                   loss_refinement="If matched-angle time gate fails, retain failure then register the protocol 25us follow-up; no automatic retry",
                   end_temperature_interpolation="80C independent holdouts never used to fit the endpoint model",
                   negative_capacity_contract="Direct -82/-80/etc signed Iq native points; neither clipping nor mirroring",
                   resources="One slot by default; never more than two 1-core native desktop workers",
                   validation_release=False),
               groups={group: sum(job["group"] == group for job in jobs) for group in dict.fromkeys(job["group"] for job in jobs)},
               formal_G4_tasks_generated=0, G4_pass=False, real_thermal_rating_pass=False)
    write_new(output, row)
    print(f"FROZEN_NATIVE_QUEUE jobs={len(jobs)} reused_static={len(reused)} roles={dict(samples_of_role)} {output}", flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
