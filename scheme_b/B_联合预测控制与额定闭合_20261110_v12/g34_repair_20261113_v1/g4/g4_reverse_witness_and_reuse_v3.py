"""Register pre-existing reverse endpoint jobs and verify usable frozen +200 rpm evidence."""
import argparse
import csv
import math
from pathlib import Path

from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources, loss_time_anchor_gate, run, static_mesh_gate
from g34_common import G2, P2, guard, read, sha, utc

import numpy as np


HERE = Path(__file__).resolve().parent


def reusable_second_speed():
    study = P2 / "transient_study_agent_v4_tight.json"
    certificate = P2 / "G2_数值电磁模型最终验收证书_20261113.json"
    certificate_data = read(certificate)
    assert certificate_data["G2_pass"] and certificate_data["native_reopen_all_original_axes"]
    g2_config = G2 / "motor_definition_v2_AH.json"
    g2 = read(g2_config)
    variant_config = HERE / "g4_independent_candidate_protocol_v3.json"
    variants = read(variant_config)
    ref = next(item["config"] for item in variants["motors"] if item["tilt_deg"] == 20)
    assert {key: value for key, value in ref.items() if key != "design_id"} == {
        key: value for key, value in g2.items() if key != "design_id"}
    trials = read(study)
    assert trials["protocol"]["rpm"] == 200 and trials["all_original_numerical_gates_pass"]
    cases = []
    for row in trials["points"]:
        if row["dt_s"] != 0.000125 or row["spatial_level"] != 3:
            continue
        path = Path(row["waveform_csv"])
        assert sha(path) == row["waveform_sha256"] and row["native_axes_complete"] and row["original_time_axes_all_identical"]
        with path.open(encoding="utf-8-sig", newline="") as raw:
            data = csv.reader(raw)
            fields = next(data)
            columns = dict(zip(fields, np.asarray(list(data), dtype=float).T))
        times = columns["time_s"]
        assert len(times) == 1601 and np.max(np.abs(times - np.arange(1601) * row["dt_s"])) < 1e-10
        positions = columns[row["position_expression"]]
        rpm = (positions[-1] - positions[0]) / (times[-1] - times[0]) * 30 / math.pi
        assert abs(rpm - 200) <= 1e-7
        current_q = float(row["current_dq_A"])
        assert current_q in (0, 80)
        assert np.max(np.abs(columns["id_A"])) < 1e-3 and np.max(np.abs(columns["iq_A"] - current_q)) < 1e-3
        mask = times >= 0.1 - 1e-10
        sampled = {}
        for name, quantity in (("stator_core_W", "CoreLoss(Stator)"), ("rotor_core_W", "CoreLoss(RotorSteel)"),
                               ("PM_eddy_W", "SolidLoss")):
            interval = columns[quantity][mask]
            sampled[name] = dict(mean=float(np.trapezoid(interval, times[mask]) / (times[-1] - times[mask][0])),
                                 maximum=float(np.max(interval)))
        assert abs(sum(sampled[name]["mean"] for name in ("stator_core_W", "rotor_core_W")) - row["core_auxiliary_W"]) < 1e-8
        assert abs(sampled["PM_eddy_W"]["mean"] - row["PM_resolved_eddy_W"]) < 1e-8
        cases.append(dict(label=row["name"], tilt_deg=20, temperature_C=row["temperature_C"], id_A=0, iq_A=current_q,
                          rpm_from_raw_position=rpm, dt_s=row["dt_s"], native_mesh_level=row["spatial_level"],
                          complete_raw_waveform=source(path), samples=sampled))
    assert {(row["temperature_C"], row["iq_A"]) for row in cases} == {(20, 0), (20, 80), (120, 0), (120, 80)}
    return dict(source_study=source(study), accepted_finite_certificate=source(certificate),
                frozen_motor_definition=source(g2_config), V20_config_equal_to_G2_except_design_id=True,
                samples=cases, matching_full_signed_G4_loss_grid=False,
                coverage_limit="Positive 200 rpm, V20 only, q=0/80 A. A q=80 A sample is not an exact current match to G4 q=82 A.")


def prepare(manifest, output):
    original = read(manifest)
    check_sources(original["source_manifest"] + original["independently_reused_sources"])
    reverse = []
    for job in original["jobs"]:
        if job["kind"] != "loss":
            continue
        params = read(job["params"]["path"])
        if (params["temperature_C"] == 120 and params["points"] == [dict(id_A=0, iq_A=82, rpm=-500)]
                and params["steel_mm"] == 5 and params["gap_mm"] == 0.5 and params["dt_s"] in (0.0001, 0.00005)):
            check_sources([job["params"], job["watchdog"]])
            reverse.append(job)
    assert len(reverse) == 4
    assert {job["group"] for job in reverse} == {"loss_corner_coarse", "loss_corner_fine"}
    jobs = [job for job in original["jobs"] if job["kind"] == "static" or job["group"] == "loss_temporal_anchor"
            or job in reverse]
    view = dict(original, utc=utc(), parent_manifest=source(manifest),
                source_manifest=original["source_manifest"] + [source(Path(__file__)), source(manifest)],
                jobs=jobs, groups={group: sum(job["group"] == group for job in jobs)
                                   for group in dict.fromkeys(job["group"] for job in jobs)},
                authorized_subgroup_description="Selection of four already frozen reverse witness jobs; no new physics, IDs, inputs or thresholds.")
    write_new(output, view)
    use = dict(schema="B_G4_SECOND_SPEED_AND_REVERSE_WITNESS_SCOPE_V3", utc=utc(),
               prior_second_speed=reusable_second_speed(), parent_manifest=source(manifest), execution_view=source(output),
               reverse_witness_labels=[job["label"] for job in reverse],
               active_native_loss_have_verified_negative_200_rpm=False,
               V21_has_second_speed_native_cases=False, active_native_rotating_cases_with_negative_iq=False,
               minimum_new_first_phase=2, complete_paired_timesteps_new_cases=4,
               no_native_job_started=True, G4_pass=False)
    write_new(output.with_name(output.stem + "_read_only_coverage.json"), use)
    print(f"REVERSE_WITNESS_PREPARED frozen_jobs={len(reverse)} reusable_V20_second_speed=4 {output}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--prepare-view", type=Path)
    parser.add_argument("--run-tag")
    parser.add_argument("--fine-after-coarse", action="store_true")
    args = parser.parse_args()
    guard()
    assert args.manifest.resolve().is_relative_to(WORK.resolve())
    assert bool(args.prepare_view) != bool(args.run_tag)
    if args.prepare_view:
        assert args.prepare_view.resolve().is_relative_to(WORK.resolve())
        prepare(args.manifest, args.prepare_view)
    else:
        view = read(args.manifest)
        assert "parent_manifest" in view and view["groups"]["loss_corner_coarse"] == view["groups"]["loss_corner_fine"] == 2
        check_sources([view["parent_manifest"]])
        assert static_mesh_gate(view)["passed"], "REVERSE_WITNESS_HELD_PENDING_STATIC_ANCHOR_CHECKPOINT"
        assert loss_time_anchor_gate(view)["passed"]
        groups = ["loss_corner_coarse", "loss_corner_fine"] if args.fine_after_coarse else ["loss_corner_coarse"]
        run(args.manifest, args.run_tag, groups, workers=1, max_new=0)
    guard()
