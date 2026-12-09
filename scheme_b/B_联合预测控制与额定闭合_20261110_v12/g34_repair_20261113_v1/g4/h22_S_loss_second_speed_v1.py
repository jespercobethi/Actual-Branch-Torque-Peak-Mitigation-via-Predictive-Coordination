"""Audit hot V20 motoring/braking loss witnesses at both speed magnitudes."""
import argparse
from pathlib import Path
import math
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import W34, guard, read, utc
from g4_collect_native_queue_v3 import difference
from g4_native_evidence_two_speed_v1 import signed_loss_case
from g4_native_queue_runner_two_speed_v1 import (
    GIB, atomic_snapshot, audit_completed_job, available_to_start, check_sources, live_resources,
    previous_attempt, run as native_run, source, write_new,
)
from g4_native_storage_plan_v3 import footprint
from g4_signed_second_speed_stage_v1 import check_saved
from h22_S_rotating_loss_sign_probes_v1 import MANIFEST as FIRST, RESULT as FIRST_RESULT
from h22_S_static_finish_v1 import PLAN as STATIC_PLAN
from h22_fullsuite_new_location_v1 import NEW


PLAN = NEW / "S_release/h22_S_loss_second_speed_manifest.json"
OUT = NEW / "S_release/h22_S_loss_second_speed_verified.json"
PROGRESS = NEW / "logs/S_loss_second_speed_live.json"


def point_key(row):
    return row["rpm"], row["iq_A"], round(row["time_step_s"]*1e6)


def prepare():
    guard()
    existing, previous, static = map(read, (FIRST, FIRST_RESULT, STATIC_PLAN))
    assert previous["manifest"] == source(FIRST) and previous["count_new"] == 2
    check_sources(existing["source_manifest"] + existing["independently_reused_sources"])
    old = existing["previous_positive_iq_loss_readbacks"]
    old += previous["new_negative_iq_native_cases"]
    assert len(old) == 6
    audit_sources = []
    for case in old:
        row = case["signed_finite_case"]
        raw, monitor = map(lambda name: Path(row[name]["path"]), ("worker_result", "watchdog_result"))
        result = signed_loss_case(raw, monitor)
        assert result == row
        monitor_json = read(monitor)
        saved = check_saved(dict(label=row["label"], params=source(monitor_json["command"][-1]), native_result=str(raw)))
        audit_sources += [row[key] for key in ("raw_waveform", "native_axes", "watchdog_result", "worker_result")]
        audit_sources += [saved["project"], *[r["source"] for r in saved["profiles"]]]
    known = {point_key(row["signed_finite_case"]) for row in old}
    assert known == {(r, q, dt) for r in (-500, 500) for q, dt in ((82, 100), (82, 50), (-82, 100))}
    watch = existing["jobs"][0]["watchdog"]
    specs = [(r, -82, 50) for r in (500, -500)] + [
        (r,q,us) for q in (82,-82) for r in (200,-200) for us in (250,125)]
    budget = math.ceil(1.35*max(footprint(Path(row["signed_finite_case"]["worker_result"]["path"]).parent)
                                ["rounded_4KiB_bytes"] for row in old)*len(specs))
    assert footprint(W34)["rounded_4KiB_bytes"] + static["storage_projection"]["estimated_incremental_bytes"] + budget + GIB <= 30*GIB
    jobs = []
    for rpm, q, us in specs:
        label = f"h22a_Sloss2_V20_T120_Q{'p' if q>0 else 'n'}82_{'P' if rpm>0 else 'N'}{abs(rpm)}_dt{us}_M1"
        params = NEW / "model_jobs" / f"{label}.json"
        write_new(params, dict(label=label, tilt_deg=20, temperature_C=120, steel_mm=5, gap_mm=.5,
            dt_s=us/1e6, points=[dict(id_A=0, iq_A=q, rpm=rpm)], native_cores=1,
            purpose="H22_matched_angle_signed_two_speed_witness"))
        jobs.append(dict(kind="loss", label=label, group=label, tilt_deg=20, temperature_C=120,
            mesh_level=1, points=1, params=source(params), watchdog=watch,
            native_result=str(NEW/"models"/label/"worker_result.json"),
            watchdog_result=str(NEW/"control"/label/"watchdog_result.json")))
    assert len(jobs) == 10 and known.isdisjoint(specs)
    write_new(PLAN, dict(schema="B_G4_NATIVE_RESUMABLE_QUEUE_V3", utc=utc(), jobs=jobs,
        groups={j["group"]:1 for j in jobs}, source_manifest=existing["source_manifest"] + [
            source(x) for x in (FIRST, FIRST_RESULT, STATIC_PLAN, Path(__file__),
                                HERE/"g4_signed_second_speed_stage_v1.py", HERE/"g4_collect_native_queue_v3.py")],
        independently_reused_sources=audit_sources, original_completed_h22_witnesses=old,
        storage_increment_ceiling_bytes=budget, output_scope="Hot Id=0 matched-angle motoring/braking anchors",
        full_current_temperature_loss_surface=False, formal_S_release=False, G4_pass=False))
    guard()
    print("H22_MATCHED_ANGLE_10_ROTATING_WITNESSES_PREPARED", PLAN, flush=True)


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    plan = read(PLAN)
    check_sources(plan["source_manifest"] + plan["independently_reused_sources"])
    baseline = live_resources()
    already = {point_key(r["signed_finite_case"]):r["signed_finite_case"] for r in plan["original_completed_h22_witnesses"]}
    completed = []
    for j in plan["jobs"]:
        atomic_snapshot(PROGRESS, dict(utc=utc(), status="running", planned_cases=10, completed_cases=len(completed),
                                      active_label=j["label"]))
        try:
            status = previous_attempt(j)[0]
            if status == "PENDING":
                why, _ = available_to_start(live_resources(), baseline, [])
                if why:
                    raise RuntimeError(why)
                native_run(PLAN, tag+"_"+j["label"], [j["group"]], workers=1, max_new=1)
            else:
                assert status == "COMPLETED", (j["label"], status)
            checked = audit_completed_job(j)
            assert checked["passed"]
            row = checked["loss"]
            key = point_key(row)
            assert key not in already
            already[key] = row
            saved = check_saved(j)
            completed.append(dict(case=row, saved_settings=saved))
        except (Exception,SystemExit) as error:
            atomic_snapshot(PROGRESS, dict(utc=utc(), status="stopped_with_evidence_preserved", planned_cases=10,
                completed_cases=len(completed), blocked_at=j["label"], error=repr(error)))
            raise
    temporal = [difference(already[r,q,coarse], already[r,q,fine])
                for r,coarse,fine in ((200,250,125),(-200,250,125),(500,100,50),(-500,100,50)) for q in (82,-82)]
    checks = []
    w0,w1 = (rpm*math.pi/30 for rpm in (200,500))
    for q in (82,-82):
        for sign in (1,-1):
            datum = {}
            for material in ("stator_core_W","rotor_core_W"):
                l0 = already[sign*200,q,125]["samples"][material]["mean"]
                l1 = already[sign*500,q,50]["samples"][material]["mean"]
                b = (l1/w1-l0/w0)/(w1-w0)
                a = l0/w0-b*w0
                datum[material] = dict(p200_W=l0, p500_W=l1, linear=a, quadratic=b, nonnegative=min(a,b)>=0)
            checks.append(dict(Iq_A=q, speed_sign=sign, native_core_components=datum,
                               passed=all(r["nonnegative"] for r in datum.values())))
    good = all(r["converged"] for r in temporal) and all(r["passed"] for r in checks)
    write_new(OUT, dict(utc=utc(), manifest=source(PLAN), confirmed_new_native_cases=completed,
        angular_time_step_checks=temporal, nonnegative_core_witnesses=checks, physical_witness_pass=good,
        scope="Finite 120 C, Id=0, Iq=±82 A and rpm=±200/±500 only",
        dynamic_loss_map_accepted=False, S_trajectories_run=0, G4_pass=False))
    atomic_snapshot(PROGRESS, dict(utc=utc(), status="complete" if good else "native_gate_failed",
                                  planned_cases=10, completed_cases=len(completed), result=source(OUT)))
    guard()
    print("H22_SECOND_SPEED_WITNESS_GATE", good, OUT, flush=True)
    if not good:
        raise SystemExit("Native temporal or passive loss shape gate failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--prepare", action="store_true")
    mode.add_argument("--tag")
    a = p.parse_args()
    if a.prepare:
        prepare()
    else:
        run(a.tag)
