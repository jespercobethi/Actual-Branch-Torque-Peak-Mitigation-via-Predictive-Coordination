"""Extend native V20 rotating losses to negative Iq in the new H22 location."""
import argparse
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import G2, W34, guard, read, sha, utc
from g4_audit_native_setup_readback_v3 import check_project
from g4_native_queue_runner_two_speed_v1 import (
    GIB, available_to_start, check_sources, live_resources, previous_attempt,
    run as native_run, source, write_new,
)
from g4_native_evidence_two_speed_v1 import signed_loss_case
from g4_native_storage_plan_v3 import footprint
from h22_fullsuite_new_location_v1 import NEW, LAYOUT, PLAN
from h22_initial_protocol_v1 import edit
from h22_S_v20_training_gap_batch_v1 import BATCH_RESULT, MANIFEST as TRAINING, verified_prerequisites


MANIFEST = NEW / "S_release/h22_S_rotating_loss_sign_probe_manifest.json"
RESULT = NEW / "S_release/h22_S_rotating_loss_sign_probe_readback.json"
GEOMETRY = HERE / "g4_independent_candidate_protocol_v3.json"
LEGACY = W34 / "g4"
REUSE = (
    (1, "g4_loss_V20_T120_Q82_P500_dt100_M1_v1", 500, .0001),
    (2, "g4_loss_V20_T120_Q82_P500_dt50_M1_v2", 500, .00005),
    (2, "g4_nq3_loss_V20_T120_Q82_N500_dt100_M1_wrapfix_20261118j", -500, .0001),
    (2, "g4_nq3_loss_V20_T120_Q82_N500_dt50_M1_wrapfix_20261118j", -500, .00005),
)


def audit(job):
    from g4_native_queue_runner_two_speed_v1 import audit_completed_job
    assert previous_attempt(job)[0] == "COMPLETED", job["label"]
    result = audit_completed_job(job)
    saved = check_project(job)
    assert result["passed"] and result["loss"]["finite_case_numeric_pass"], job["label"]
    return dict(signed_finite_case=result["loss"], saved_native_configuration=saved)


def reused_case(version, label, rpm, dt):
    result = LEGACY / f"native_loss_v{version}" / label / "worker_result.json"
    monitor = LEGACY / f"loss_control_v{version}" / label / "watchdog_result.json"
    receipt = read(monitor)
    job_ref, worker_ref = map(source, (receipt["command"][-1], receipt["command"][-3]))
    assert job_ref["sha256"] == receipt["job_sha256"] and worker_ref["sha256"] == receipt["worker_sha256"]
    assert GEOMETRY.name in Path(worker_ref["path"]).read_text(encoding="utf-8-sig")
    row = signed_loss_case(result, monitor)
    assert (row["tilt_deg"], row["temperature_C"], row["rpm"], row["id_A"], row["iq_A"], row["time_step_s"]) == (
        20, 120, rpm, 0, 82, dt)
    assert row["mesh"] == dict(steel_mm=5, gap_mm=.5) and row["finite_case_numeric_pass"]
    saved = check_project(dict(kind="loss", label=label, group=label, params=job_ref, native_result=str(result),
                               tilt_deg=20, temperature_C=120, mesh_level=1))
    return dict(signed_finite_case=row, saved_native_configuration=saved,
                original_worker_source=worker_ref, original_job_input=job_ref)


def prepare():
    guard()
    root, training = map(read, (PLAN, TRAINING))
    check_sources(root["source_manifest"] + training["source_manifest"])
    assert source(GEOMETRY) in root["source_manifest"]
    v20, = [m for m in read(GEOMETRY)["motors"] if m["tilt_deg"] == 20]
    # The reused raw audit evaluates copper from the same Rs20 as V20.
    rs = G2 / "geometric_export_AH.json"
    assert v20["derived"]["Rs_phase_20C_ohm"] == read(rs)["Rs_phase_20C_ohm"]
    previous = [reused_case(*item) for item in REUSE]
    old_w = HERE / "g4_rotating_loss_worker_two_speed_v1.py"
    old_v = HERE / "g4_loss_watchdog_two_speed_v1.py"
    worker = HERE / "h22_S_rotating_loss_worker_v1.py"
    watchdog = HERE / "h22_S_rotating_loss_watchdog_v1.py"
    dest = "g4/h22_fullsuite_20261119ag/"
    w = edit(old_w, worker, [
        ("folder=W34/'g4/native_loss_v2'/label", f"folder=W34/'{dest}models'/label"),
        ("folder=W34/'g4/native_loss_v2'/job['label']", f"folder=W34/'{dest}models'/job['label']"),
    ])
    v = edit(old_v, watchdog, [
        ("control=W34/'g4/loss_control_v2'/label", f"control=W34/'{dest}control'/label"),
        (old_w.name, worker.name),
        ("progress=W34/'g4/native_loss_v2'/label", f"progress=W34/'{dest}models'/label"),
        ("result=W34/'g4/native_loss_v2'/label", f"result=W34/'{dest}models'/label"),
    ])
    jobs = []
    for rpm, name in ((500, "P500"), (-500, "N500")):
        label = f"h22a_Sloss_V20_T120_Qn82_{name}_dt100_M1"
        params = NEW / "model_jobs" / f"{label}.json"
        write_new(params, dict(label=label, tilt_deg=20, temperature_C=120, steel_mm=5, gap_mm=.5,
            dt_s=.0001, points=[dict(id_A=0, iq_A=-82, rpm=rpm)], native_cores=1,
            purpose="H22_S_V20_finite_rotating_negative_q_current_probe"))
        jobs.append(dict(kind="loss", label=label, group=label, tilt_deg=20, temperature_C=120,
            mesh_level=1, points=1, params=source(params), watchdog=v,
            native_result=str(NEW / "models" / label / "worker_result.json"),
            watchdog_result=str(NEW / "control" / label / "watchdog_result.json")))
    prior_sources = [item["signed_finite_case"][key] for item in previous for key in
        ("native_axes", "raw_waveform", "native_project", "worker_result", "watchdog_result")]
    write_new(MANIFEST, dict(schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), jobs=jobs,
        groups={j["group"]: 1 for j in jobs}, source_manifest=root["source_manifest"] + [
            source(x) for x in (PLAN, TRAINING, GEOMETRY, LAYOUT, rs, old_w, old_v,
                HERE / "g4_native_queue_runner_two_speed_v1.py", HERE / "g4_native_evidence_two_speed_v1.py",
                HERE / "g4_signed_motion_wrap_v1.py", Path(__file__))] + [w, v],
        independently_reused_sources=prior_sources, previous_positive_iq_loss_readbacks=previous,
        status="PREPARED_SIGNED_ROTATING_LOSS_PILOT", completes_full_speed_dq_temperature_map=False,
        conditional_native_simulation_only=True, G4_pass=False))
    print("H22_S_SIGNED_LOSS_4_POSITIVE_CASES_REREAD_2_NEGATIVE_CASES_PREPARED", MANIFEST, flush=True)
    guard()


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    verified_prerequisites()
    training = read(BATCH_RESULT)
    check_sources(training["new_native_receipts"])
    assert training["manifest"] == source(TRAINING) and training["new_native_points"] == 48
    manifest = read(MANIFEST)
    check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
    baseline = live_resources()
    completed = []
    for job in manifest["jobs"]:
        status = previous_attempt(job)[0]
        if status == "PENDING":
            state = live_resources()
            reason, _ = available_to_start(state, baseline, [])
            if reason:
                raise RuntimeError(reason)
            if footprint(NEW)["rounded_4KiB_bytes"] + .14*GIB > 2*GIB:
                raise RuntimeError("H22 new model location allowance reached")
            native_run(MANIFEST, tag + "_" + job["label"], [job["group"]], workers=1, max_new=1)
        else:
            assert status == "COMPLETED", (job["label"], status)
        checked = audit(job)
        assert Path(checked["signed_finite_case"]["native_project"]["path"]).resolve().is_relative_to((NEW / "models").resolve())
        completed.append(checked)
    assert len(completed) == 2
    write_new(RESULT, dict(utc=utc(), manifest=source(MANIFEST), training_batch=source(BATCH_RESULT),
        new_negative_iq_native_cases=completed, count_new=2, count_existing_positive_rechecked=4,
        still_needed=["negative-Iq temporal/mesh fineness comparison",
                      "both signs at lower speed, additional current and temperature coverage"],
        completes_full_speed_dq_temperature_map=False, S_trajectories_run=0, G4_pass=False))
    print("H22_S_SIGNED_LOSS_NEGATIVE_IQ_PILOT_FINITE_CASES", RESULT, flush=True)
    guard()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    args = parser.parse_args()
    if args.prepare:
        prepare()
    else:
        run(args.tag)
