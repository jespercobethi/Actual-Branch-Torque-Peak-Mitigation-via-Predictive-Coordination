"""Export and read back the registered independent H22 V/S inputs after D/C (V6d-Full-10A + v6d_p2)."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time

import numpy as np
import psutil

from g4_cpp_common import EVIDENCE, ROOT, WORK, guard, read, utc, write_new
from g4_dc_exogenous import load_profile
from g4_export_dc_v4 import held
from g4_native_queue_runner_v3 import check_sources, live_resources, source
from h22_S_closedloop_ports_v6d_p2 import V1_OBSERVED_FAILURE, qualify
from h22_S_dc_campaign_v6d_p2 import CALIBRATION, DEVELOPMENT, NOMINAL_THERMAL, wait_slot
from h22_S_nominal_binding_v1 import NEW, TASKS
from h22_S_observed_development_v6d_p2 import OUT as OBSERVED
from h22_fullsuite_new_location_v1 import AUTH


RESULT = NEW / "S_release/h22_S_formal_VS_private_input_receipt_v1.json"
SOURCE = Path(__file__).with_name("h22_S_export_vs_v1.m")
REGISTER = EVIDENCE / "g4_new_seed_registration_root_v1.json"
TEMPS = {"validation": 40, "stress": 100}


def freeze():
    authority = qualify()
    d, c = map(read, (DEVELOPMENT, CALIBRATION))
    assert d["qualified_model"] == c["qualified_model"] == authority.sources
    assert d["phase_averaged_nominal_tangent"] is True and c["phase_averaged_nominal_tangent"] is True
    assert len(d["records"]) == 384 and len(c["records"]) == 96
    assert c["all_numerically_complete"] and c["development_freeze"] == source(DEVELOPMENT)
    assert all(r["completed"] for r in c["records"])
    assert d["selected"] == c["same_selected_scales"]
    assert read(NOMINAL_THERMAL)["conditional_S_thermal_screen_pass"]
    check_sources([r["result"] for r in d["records"] + c["records"]])
    binding = dict(
        schema="H22_CONDITIONALLY_QUALIFIED_VS_INPUT_RELEASE_V1", qualified_model=authority.sources,
        phase_averaged_nominal_tangent=True,
        observed_v2_phaseavg=source(OBSERVED / "observed_development_results.json"),
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        development=source(DEVELOPMENT), calibration=source(CALIBRATION), conditional_thermal=source(NOMINAL_THERMAL),
        protocol=source(TASKS), seed_registration=source(REGISTER), generator=source(SOURCE),
        independent_task_counts={"validation": 80, "stress": 16}, preselected_gains=d["selected"],
        same_H22_resources_and_exogenous_for_two_policies=True,
        original_public_input_widths=[14, 2, 3], engineering_or_hardware_qualification=False,
    )
    if AUTH.exists():
        assert read(AUTH)["binding"] == binding
    else:
        write_new(AUTH, dict(utc=utc(), binding=binding, formal_V_S_trajectories_run=0, G4_pass=False))
    return source(AUTH)


def check_profile(metadata):
    p = load_profile(metadata)
    m = p.metadata
    scenario = m["scenario"]
    t = p.times
    np.testing.assert_array_equal(t, np.arange(60001) * .0001)
    x = np.clip((t - scenario["reference_start"]) / scenario["reference_duration"], 0., 1.)
    amp = scenario["reference_amplitude"]
    speed = amp / scenario["reference_duration"] * (30 * x**2 - 60 * x**3 + 30 * x**4)
    np.testing.assert_allclose(p.reference, amp * (10 * x**3 - 15 * x**4 + 6 * x**5), rtol=0, atol=1e-13)
    np.testing.assert_allclose(p.reference_speed[:-1:10], speed[:-1:10], rtol=0, atol=1e-13)
    np.testing.assert_array_equal(p.load, held(scenario["load_schedule"], t).ravel())
    np.testing.assert_array_equal(p.true_capacity, held(scenario["capacity_schedule"], t))
    np.testing.assert_array_equal(p.received_capacity, held(
        scenario["capacity_schedule"], np.maximum(0, t - scenario["report_delay"]),
    ))
    b = np.broadcast_to(np.asarray(m["transferred_ratios"]["b_initial"]), p.friction_ratio.shape).copy()
    if "friction_time" in scenario:
        b[t >= scenario["friction_time"]] *= scenario["friction_factor"]
    np.testing.assert_allclose(p.friction_ratio, b, rtol=0, atol=1e-12)
    assert m["temperature_scenarios_C"] == [TEMPS[m["stage"]]]
    assert m["maximum_vector_reference_difference"] < 1e-13
    return p


def audit(entry, root, preferences, sources):
    stage = entry["stage"]
    prefix = stage[0].upper()
    draft = read(root / "matlab_draft_manifest.json")
    assert draft["schema"] == "B_H22_PRIVATE_EXOGENOUS_VS_DRAFT_V1" and draft["formal_V_or_S_generated"]
    assert draft["count"] == entry["count"] and draft["stage"] == stage
    assert Path(draft["tempdir"]).resolve() == (WORK / "_temp").resolve()
    assert Path(draft["prefdir"]).resolve() == preferences.resolve()
    expected = {Path(r["path"]).resolve(): r for r in sources}
    for item in draft["sources"]:
        path = Path(item["path"]).resolve()
        assert path in expected and source(path)["sha256"] == expected[path]["sha256"]
    items = []
    for seed in entry["cases"]:
        label = f"{prefix}{seed['index']:03d}"
        raw = root / f"{label}.bin"
        r = read(root / f"{label}_draft.json")
        assert r["case_id"] == label and r["stage"] == stage
        assert r["index"] == seed["index"] and r["source_class"] == seed["original_class"]
        assert r["plant_seed"] == seed["plant_seed"] and r["noise_seed"] == seed["noise_seed"]
        assert Path(r["path"]).resolve() == raw.resolve() and r["bytes"] == raw.stat().st_size
        assert r["original_predeclared_heavy"] == seed["original_predeclared_heavy"] and not r["formal_G4_pass"]
        assert r["temperature_scenarios_C"] == TEMPS[stage]
        r["temperature_scenarios_C"] = [TEMPS[stage]]
        ref = source(raw)
        r["sha256"] = ref["sha256"]
        m = root / "verified_metadata" / f"{label}_metadata.json"
        write_new(m, r)
        check_profile(m)
        items.append(dict(
            case=label, metadata=source(m), source=ref,
            plant_seed=r["plant_seed"], noise_seed=r["noise_seed"],
        ))
    output = root / "verified_metadata/manifest.json"
    write_new(output, dict(
        schema="B_H22_PRIVATE_EXOGENOUS_VS_AUDITED_V1", utc=utc(), stage=stage,
        cases=items, protocol=source(TASKS), seed_registry=source(REGISTER), G4_pass=False,
    ))
    return dict(stage=stage, count=len(items), manifest=source(output))


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    authority = freeze()
    wait_slot(live_resources(), "independent_inputs")
    entries = [r for r in read(TASKS)["random_seeds"] if r["stage"] in TEMPS]
    assert {r["stage"]: r["count"] for r in entries} == {"validation": 80, "stress": 16}
    preferences = WORK / "_matlabprefs" / tag
    preferences.mkdir(parents=True, exist_ok=False)
    g1 = ROOT.parent / "G1_控制性能修复_20261109_v3"
    vendor = g1 / "source_g0/vendor/source"
    sources = [source(x) for x in (
        SOURCE, Path(__file__), g1 / "src/setup_g1.m",
        g1 / "source_g0/dependency/week3_matlab/+bweek3/sample.m", vendor / "+coord/case_config.m",
        vendor / "+pitch/parameters.m", vendor / "+pitch/reference.m", vendor / "+pitch/scenario_at.m", TASKS, REGISTER,
    )]
    destinations = {r["stage"]: WORK / "tasks" / f"{r['stage']}_{tag}" for r in entries}
    assert all(not p.exists() for p in destinations.values())
    env = dict(os.environ, MATLAB_PREFDIR=str(preferences), TEMP=str(WORK / "_temp"), TMP=str(WORK / "_temp"))
    cmd = "g4_settings=settings;addpath('" + SOURCE.parent.as_posix().replace("'", "''") + f"');{SOURCE.stem}('{tag}');"
    native_log = ROOT / "logs" / f"{tag}.matlab.log"
    stdout = WORK / f"{tag}_matlab_stdout.log"
    args = ["E:/matlab/bin/matlab.exe", "-wait", "-batch", cmd, "-logfile", str(native_log)]
    final = []
    error = None
    with stdout.open("xb") as output:
        process = subprocess.Popen(
            args, cwd=WORK, env=env, stdout=output, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        start = time.monotonic()
        try:
            while not all((p / "matlab_draft_manifest.json").is_file() for p in destinations.values()):
                if process.poll() is not None or time.monotonic() - start > 600:
                    raise RuntimeError("MATLAB exited or timed out before independent V/S audit")
                time.sleep(.25)
            assert process.poll() is None
            final = [audit(r, destinations[r["stage"]], preferences, sources) for r in entries]
            check_sources([authority] + sources)
            (WORK / "tasks" / f"{tag}_audit_ok.flag").write_text("independent profiles verified\n", encoding="ascii")
        except Exception as err:
            error = repr(err)
            (WORK / "tasks" / f"{tag}_audit_failed.flag").write_text(error, encoding="utf-8")
        try:
            process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            error = error or "MATLAB exit timeout after input readback"
            owned = psutil.Process(process.pid)
            for row in owned.children(recursive=True):
                try:
                    row.kill()
                except psutil.NoSuchProcess:
                    pass
            process.kill()
            process.wait(timeout=15)
    good = error is None and process.returncode == 0 and len(final) == 2
    write_new(RESULT, dict(
        utc=utc(), release=authority, manifest_sources=sources, stages=final,
        matlab=source(native_log) if native_log.is_file() else None, stdout=source(stdout),
        actual_exit_code=process.returncode, verified_independent_inputs=good,
        audit_error=error, control_outcomes_generated=0, G4_pass=False,
    ))
    guard()
    print("H22_VS_EXOGENOUS_NATIVE_EXPORT_V6DP2", good, RESULT, flush=True)
    if not good:
        raise SystemExit("The independent MATLAB profile generation failed")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tag", required=True)
    run(p.parse_args().tag)
