"""Prepare the unmodified v5 loss-grid manifest from the verified v2b (band_sides=7200) M5 zero-q refinement."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_native_queue_runner_two_speed_v1 import check_sources, previous_attempt, source, write_new
from h22_fullsuite_new_location_v1 import NEW
from h22_S_loss_nonzero_continuation_v1 import PLAN as NONZERO_PLAN, OUT as NONZERO_RESULT
from h22_S_zero_q_m5_band7200_v2b import PLAN as M5_V2B_PLAN, OUT as M5_V2B_RESULT
from h22_S_dynamic_loss_experiment_v5 import PLAN, slot_key


def prepare():
    guard()
    original = NEW / "S_release/h22_S_loss_grid_manifest_v3.json"
    planned = read(original)
    zero_plan, zero_result = M5_V2B_PLAN, M5_V2B_RESULT
    zero, nonzero = map(read, (zero_result, NONZERO_RESULT))
    assert zero["manifest"] == source(zero_plan) and zero["all_zero_q_gates_pass"]
    assert nonzero["plan"] == source(NONZERO_PLAN) and nonzero["completed_nonzero_cases"] == 36
    zref, nref = map(read, (zero_plan, NONZERO_PLAN))
    for p in (planned, zref, nref):
        check_sources(p["source_manifest"])
    options = {tuple(row["coordinate"]): row["selected"] for row in zero["coordinate_evidence"]}
    assert len(options) == 16 and all(options.values())
    native = []
    for j in planned["jobs"]:
        params = read(j["params"]["path"])
        k = slot_key(dict(params["points"][0], temperature_C=j["temperature_C"]))
        chosen = options.get(k, j) if j["phase"] == "grid" else j
        physical = read(chosen["params"]["path"])
        assert slot_key(dict(physical["points"][0], temperature_C=chosen["temperature_C"])) == k
        assert chosen["phase"] == j["phase"]
        native.append(chosen)
    assert len(native) == 60
    from h22_S_loss_precision_runner_v1 import audit_completed_job
    completed = [j for j in native if j["phase"] != "blind"]
    withheld = [j for j in native if j["phase"] == "blind"]
    assert len(completed) == 52 and len(withheld) == 8
    assert all(previous_attempt(j)[0] == "COMPLETED" and audit_completed_job(j)["passed"] for j in completed)
    assert all(previous_attempt(j)[0] == "PENDING" for j in withheld)
    seen = {}
    lineage = []
    for row in planned["source_manifest"] + zref["source_manifest"] + nref["source_manifest"]:
        if row["path"] in seen:
            assert seen[row["path"]] == row["sha256"], row["path"]
            continue
        seen[row["path"]] = row["sha256"]
        lineage.append(row)
    for x in (original, Path(__file__), NONZERO_PLAN, NONZERO_RESULT, zero_plan, zero_result):
        s = source(x)
        if s["path"] not in seen:
            seen[s["path"]] = s["sha256"]
            lineage.append(s)
    planned["source_manifest"] = lineage
    write_new(PLAN, dict(
        planned, utc=utc(), jobs=native, groups={j["group"]: 1 for j in native},
        parent_manifest=source(original), same_60_coordinates=True, original_failed_raw_preserved=True,
        resolution_selection="Every admitted zero-q point meets the original 5 percent field criterion (M5 band_sides=7200 v2b).",
        reused_completed_native_runs=52, independent_data_unopened=True, G4_pass=False
    ))
    guard()
    print("H22_RECOVERED_NATIVE_MAP_52_READY_FOR_UNOPENED_8_V2B", PLAN, flush=True)


if __name__ == "__main__":
    prepare()
