"""Verify saved Maxwell setup geometry controls and actual one-core mesh profiles."""
import argparse
from collections import defaultdict
from pathlib import Path
import re

from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources, previous_attempt
from g34_common import guard, read, sha, utc


def block(contents, name):
    regex = re.compile(r"^([ \t]*)\$begin '" + re.escape(name) + r"'\s*\n(.*?)^\1\$end '" +
                       re.escape(name) + r"'\s*$", re.M | re.S)
    matches = list(regex.finditer(contents))
    assert len(matches) == 1, (name, len(matches))
    return matches[0].group(2)


def native_setting(contents, name):
    value = re.findall(r"^\s*" + re.escape(name) + r"=(.*?)\s*$", contents, flags=re.M)
    assert len(value) == 1, (name, value)
    return value[0].strip("'")


def numeric_units(contents, name, units):
    value = native_setting(contents, name)
    assert value.endswith(units), (name, value)
    return float(value[:-len(units)])


def check_project(job):
    original = read(job["native_result"])
    job_input = read(job["params"]["path"])
    pathname = Path(original["project"])
    assert sha(pathname) == original["project_sha256"]
    text = pathname.read_text(encoding="utf-8-sig")
    mesh = block(text, "MeshOperations")
    steel_mm = numeric_units(block(mesh, "MotorLength"), "MaxLength", "mm")
    gap_mm = numeric_units(block(mesh, "AirgapLength"), "MaxLength", "mm")
    assert steel_mm == job_input["steel_mm"] and gap_mm == job_input["gap_mm"]
    assert native_setting(block(mesh, "CylindricalGap1"), "UseBandMappingAngle") == "false"
    expected_setups = [point["setup"] for point in original["points"]] if job["kind"] == "static" else ["G4Signed500"]
    timestep = 0.000125 if job["kind"] == "static" else job_input["dt_s"]
    stop = 0.000125 if job["kind"] == "static" else 0.08
    setups = []
    for name in expected_setups:
        setup = block(block(text, "SolveSetups"), name)
        assert float(native_setting(setup, "NonlinearSolverResidual")) == 1e-7
        assert native_setting(setup, "TimeIntegrationMethod") == "0"
        assert native_setting(setup, "UseAdaptiveTimeStep") == "false"
        assert numeric_units(setup, "TimeStep", "s") == timestep
        assert numeric_units(setup, "StopTime", "s") == stop
        setups.append(dict(name=name, dt_s=timestep, stop_s=stop, nonlinear_residual=1e-7,
                           native_method_value=0, adaptive_dt=False))
    profiles = []
    for profile in sorted(pathname.with_suffix(".aedtresults").rglob("*.profile")):
        raw = profile.read_text(encoding="utf-8-sig")
        refine_lines = [line for line in raw.splitlines() if "ProfileItem('  Manual Refine'" in line]
        cores_lines = [line for line in raw.splitlines() if "ProfileItem('HPC Settings'" in line]
        assert len(refine_lines) == len(cores_lines) == 1, profile
        triangles = int(re.search(r"Triangles\\',\s*(\d+)", refine_lines[0]).group(1))
        cores = int(re.search(r"Cores\\',\s*(\d+)", cores_lines[0]).group(1))
        assert triangles > 0 and cores == 1
        profiles.append(dict(triangles_after_manual_refinement=triangles, solve_cores=cores, native_profile=source(profile)))
    assert len(profiles) == len(expected_setups)
    return dict(label=job["label"], group=job["group"], tilt_deg=job["tilt_deg"], temperature_C=job["temperature_C"],
                steel_mm=steel_mm, gap_mm=gap_mm, mesh_level=job["mesh_level"], setups=setups,
                use_band_mapping_angle=False, run_project=source(pathname), native_profiles=profiles)


def main(manifest_path, output):
    guard()
    assert manifest_path.resolve().is_relative_to(WORK.resolve()) and output.resolve().is_relative_to(WORK.resolve())
    manifest = read(manifest_path)
    check_sources(manifest["source_manifest"])
    group_mesh = defaultdict(dict)
    complete = []
    failures = []
    for item in manifest["jobs"]:
        status, _ = previous_attempt(item)
        if status != "COMPLETED":
            continue
        try:
            row = check_project(item)
            complete.append(row)
            if item["group"] == "static_mesh_anchor":
                triangles = [data["triangles_after_manual_refinement"] for data in row["native_profiles"]]
                group_mesh[(row["tilt_deg"], row["temperature_C"])][row["mesh_level"]] = [
                    min(triangles), max(triangles)]
        except (AssertionError, AttributeError, OSError, ValueError, KeyError) as error:
            failures.append(dict(label=item["label"], error=repr(error)))
    mesh = []
    for group, levels in sorted(group_mesh.items()):
        distinct = set(levels) == {1, 2, 3} and levels[1][1] < levels[2][0] and levels[2][1] < levels[3][0]
        mesh.append(dict(tilt_deg=group[0], temperature_C=group[1],
                         profile_triangles_min_max_by_level=levels, completed_three_distinct_native_meshes=distinct))
    result = dict(schema="B_G4_SAVED_NATIVE_SETUP_READBACK_V3", utc=utc(), source=source(Path(__file__)),
                  manifest=source(manifest_path), completed_native_readbacks=complete, failed_native_readbacks=failures,
                  mesh_profiles=mesh, all_four_static_mesh_profiles_distinct=len(mesh) == 4
                  and all(row["completed_three_distinct_native_meshes"] for row in mesh), G4_pass=False)
    write_new(output, result)
    print(f"NATIVE_SETUP_READBACK verified={len(complete)} failed={len(failures)} {output}", flush=True)
    guard()
    if failures or not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.manifest, args.output)
