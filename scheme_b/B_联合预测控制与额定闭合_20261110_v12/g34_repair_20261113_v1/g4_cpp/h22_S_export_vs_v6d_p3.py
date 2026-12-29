"""Register brand-new disjoint independent V80_v2 / S16_v2 seeds, freeze AUTH_V2, and run clean MATLAB export (v6d_p3).

Strictly additive: preserves all v1..v6d_p2b receipts and original v1 V80/S16 seeds completely untouched.
Uses -noFigureWindows + pause(5) to ensure clean MATLAB R2021b exit (strict actual_exit_code == 0).
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time

import psutil

from g4_cpp_common import EVIDENCE, ROOT, WORK, guard, read, utc, write_new
from g4_native_queue_runner_v3 import check_sources, live_resources, source
from h22_S_closedloop_ports_v6d_p2 import V1_OBSERVED_FAILURE, qualify
from h22_S_dc_campaign_v6d_p2 import NOMINAL_THERMAL
from h22_S_dc_v6d_p3 import CALIBRATION, DEVELOPMENT, PRIOR_V1_INDEPENDENT, wait_slot_p3
from h22_S_export_vs_v6d_p2 import REGISTER as PRIOR_V1_REGISTER, TEMPS, check_profile
from h22_S_nominal_binding_v1 import NEW, TASKS
from h22_S_observed_development_v6d_p2 import OUT as OBSERVED


SEED_REG_V2 = NEW / "S_release/h22_v6dp3_seed_registration_v2.json"
AUTH_V2 = NEW / "S_release/h22_qualified_plant_and_run_binding_v2_p3.json"
RESULT = NEW / "S_release/h22_S_formal_VS_private_input_receipt_v3_p3.json"
SOURCE = Path(__file__).with_name("h22_S_export_vs_v2_p3.m")
FRESH_BASES = {"validation": (80, 3405100), "stress": (16, 3406100)}


def ensure_seed_registration_v2():
    """Pre-register disjoint V80_v2 (base 3405100) and S16_v2 (base 3406100) seeds."""
    prior_reg = read(PRIOR_V1_REGISTER)
    used_plant = set()
    used_noise = set()
    for g in prior_reg["groups"]:
        for c in g["cases"]:
            used_plant.add(int(c["plant_seed"]))
            used_noise.add(int(c["noise_seed"]))
    for old_base in (3360100, 3360200):
        for i in range(1, 500):
            used_plant.add(old_base + i)
            used_noise.add(old_base * 1000 + i)

    groups = []
    for stage, (count, base) in FRESH_BASES.items():
        cases = []
        for idx in range(1, count + 1):
            p_seed = base + idx
            n_seed = base * 1000 + idx
            assert p_seed not in used_plant, f"PLANT_SEED_COLLISION: {p_seed}"
            assert n_seed not in used_noise, f"NOISE_SEED_COLLISION: {n_seed}"
            assert n_seed < 2**32
            cls = ((idx - 1) % 4) + 1
            cases.append(dict(
                index=idx, plant_seed=p_seed, noise_seed=n_seed,
                original_class=cls, original_predeclared_heavy=(cls == 3),
            ))
        groups.append(dict(stage=stage, count=count, base=base, cases=cases))

    if SEED_REG_V2.exists():
        reg = read(SEED_REG_V2)
        assert reg["groups"] == groups
    else:
        write_new(SEED_REG_V2, dict(
            utc=utc(),
            schema="H22_V6DP3_FRESH_DISJOINT_VS_SEED_REGISTRATION_V2",
            status="REGISTERED_DISJOINT_FROM_V1",
            prior_v1_seed_registration=source(PRIOR_V1_REGISTER),
            disjoint_from_all_v1_and_week3_seeds=True,
            groups=groups,
        ))
    return source(SEED_REG_V2), read(SEED_REG_V2)


def freeze_v2(seed_reg_ref):
    authority = qualify()
    d, c = map(read, (DEVELOPMENT, CALIBRATION))
    assert d["qualified_model"] == c["qualified_model"] == authority.sources
    assert d["phase_averaged_nominal_tangent"] is True and c["phase_averaged_nominal_tangent"] is True
    assert d["trials"] == 384 and len(c["records"]) == 96
    assert c["all_numerically_complete"] and c["development_freeze"] == source(DEVELOPMENT)
    assert all(r["completed"] for r in c["records"])
    assert d["selected"] == c["same_selected_scales"] == {"policy0_window": 1.0, "risk_s45_e1000_a10": 1.0}
    assert read(NOMINAL_THERMAL)["conditional_S_thermal_screen_pass"]
    check_sources([r["result"] for r in c["records"]])
    binding = dict(
        schema="H22_CONDITIONALLY_QUALIFIED_VS_INPUT_RELEASE_V2_P3",
        qualified_model=authority.sources,
        phase_averaged_nominal_tangent=True,
        rmse_constrained_d_selection=True,
        observed_v2_phaseavg=source(OBSERVED / "observed_development_results.json"),
        retained_prior_v1_observed_failure=source(V1_OBSERVED_FAILURE),
        retained_prior_v1_independent_result=source(PRIOR_V1_INDEPENDENT) if PRIOR_V1_INDEPENDENT.is_file() else None,
        development_v2_p3=source(DEVELOPMENT),
        calibration_v2_p3=source(CALIBRATION),
        conditional_thermal=source(NOMINAL_THERMAL),
        protocol=source(TASKS),
        seed_registration_v2=seed_reg_ref,
        generator=source(SOURCE),
        independent_task_counts={"validation": 80, "stress": 16},
        preselected_gains=d["selected"],
        same_H22_resources_and_exogenous_for_two_policies=True,
        original_public_input_widths=[14, 2, 3],
        engineering_or_hardware_qualification=False,
    )
    if AUTH_V2.exists():
        assert read(AUTH_V2)["binding"] == binding
    else:
        write_new(AUTH_V2, dict(utc=utc(), binding=binding, formal_V2_S2_trajectories_run=0, G4_pass=False))
    return source(AUTH_V2)


def audit_v2(entry, root, preferences, sources, seed_reg_ref):
    stage = entry["stage"]
    prefix = stage[0].upper()
    draft = read(root / "matlab_draft_manifest.json")
    assert draft["schema"] == "B_H22_PRIVATE_EXOGENOUS_VS_DRAFT_V2_P3" and draft["formal_V_or_S_generated"]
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
        schema="B_H22_PRIVATE_EXOGENOUS_VS_AUDITED_V2_P3", utc=utc(), stage=stage,
        cases=items, protocol=source(TASKS), seed_registry_v2=seed_reg_ref, G4_pass=False,
    ))
    return dict(stage=stage, count=len(items), manifest=source(output))


def run(tag):
    guard()
    assert re.fullmatch("[A-Za-z0-9_]+", tag)
    seed_reg_ref, seed_reg = ensure_seed_registration_v2()
    authority = freeze_v2(seed_reg_ref)
    wait_slot_p3(live_resources(), "independent_inputs_v6d_p3")
    entries = seed_reg["groups"]
    assert {r["stage"]: r["count"] for r in entries} == {"validation": 80, "stress": 16}
    preferences = WORK / "_matlabprefs" / tag
    preferences.mkdir(parents=True, exist_ok=False)
    g1 = ROOT.parent / "G1_控制性能修复_20261109_v3"
    vendor = g1 / "source_g0/vendor/source"
    sources = [source(x) for x in (
        SOURCE, Path(__file__), g1 / "src/setup_g1.m",
        g1 / "source_g0/dependency/week3_matlab/+bweek3/sample.m", vendor / "+coord/case_config.m",
        vendor / "+pitch/parameters.m", vendor / "+pitch/reference.m", vendor / "+pitch/scenario_at.m",
        TASKS, SEED_REG_V2,
    )]
    destinations = {r["stage"]: WORK / "tasks" / f"{r['stage']}_{tag}" for r in entries}
    assert all(not p.exists() for p in destinations.values())
    env = dict(os.environ, MATLAB_PREFDIR=str(preferences), TEMP=str(WORK / "_temp"), TMP=str(WORK / "_temp"))
    cmd = "g4_settings=settings;addpath('" + SOURCE.parent.as_posix().replace("'", "''") + f"');{SOURCE.stem}('{tag}');pause(5);"
    native_log = ROOT / "logs" / f"{tag}.matlab.log"
    stdout = WORK / f"{tag}_matlab_stdout.log"
    args = ["E:/matlab/bin/matlab.exe", "-wait", "-noFigureWindows", "-batch", cmd, "-logfile", str(native_log)]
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
                    raise RuntimeError("MATLAB exited or timed out before independent V2/S2 audit")
                time.sleep(.25)
            assert process.poll() is None
            final = [audit_v2(r, destinations[r["stage"]], preferences, sources, seed_reg_ref) for r in entries]
            check_sources([authority] + sources)
            (WORK / "tasks" / f"{tag}_audit_ok.flag").write_text("independent v2_p3 profiles verified\n", encoding="ascii")
        except Exception as err:
            error = repr(err)
            (WORK / "tasks" / f"{tag}_audit_failed.flag").write_text(error, encoding="utf-8")
        try:
            process.wait(timeout=60)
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
        utc=utc(), schema="H22_V6DP3_INDEPENDENT_VS_V2_INPUT_RECEIPT",
        release=authority, seed_registration_v2=seed_reg_ref, manifest_sources=sources, stages=final,
        matlab=source(native_log) if native_log.is_file() else None, stdout=source(stdout),
        actual_exit_code=process.returncode, verified_independent_inputs=good,
        audit_error=error, control_outcomes_generated=0, G4_pass=False,
    ))
    guard()
    print("H22_VS_EXOGENOUS_NATIVE_EXPORT_V6DP3", good, process.returncode, RESULT, flush=True)
    if not good:
        raise SystemExit(f"Independent MATLAB v2_p3 export failed: rc={process.returncode}, err={error}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tag", required=True)
    run(p.parse_args().tag)
