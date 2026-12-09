"""Apply a low-order d-axis curvature hypothesis to the measured H22 S slice."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_fit_native_coenergy_v3 import PROTOCOL
from g4_native_queue_runner_v3 import check_sources, source, static_mesh_gate, write_new
from h22_S_partial_training_diagnostic_v1 import GEOMETRY, NEW, inspect_family
from h22_S_v20_verified_field_coverage_v1 import COLD, SNAPSHOT


def main():
    guard()
    snapshot = read(SNAPSHOT)
    assert not snapshot["old_blind_holdout_outputs_opened"]
    measured = snapshot["measured_table"]
    assert len(measured) == 452
    check_sources(snapshot["loaded_sources"] + [r["raw_waveform"] for r in measured])
    manifest = read(COLD)
    frozen = read(manifest["freeze_plan"]["path"])
    layout = read(frozen["prior_coordinate_rank_proposal"]["path"])
    check_sources([manifest["freeze_plan"], frozen["prior_coordinate_rank_proposal"], frozen["original_manifest"]])
    geometry, = [r["derived"] for r in read(GEOMETRY)["motors"] if r["tilt_deg"] == 20]
    protocol = read(PROTOCOL)
    mesh = static_mesh_gate(read(frozen["original_manifest"]["path"]))
    reports = []
    # Shared scalar potential. Suppress unobserved angular d-axis curvature
    # while retaining every original term of order zero or one in Id.
    for family in layout["family_terms"]:
        reduced = dict(family, name=family["name"] + "_smooth_d_curvature", terms=[
            t for t in family["terms"] if t[0] < 2 or (t[2] == 0 and t[1] <= 3)])
        reports.append(inspect_family(reduced, measured, protocol, geometry, source(SNAPSHOT), mesh))
    result = NEW / "S_release/h22_S_static_curvature_diagnostic_452.json"
    write_new(result, dict(utc=utc(), field_training=source(SNAPSHOT), implementation=source(Path(__file__)),
        family_layout=frozen["prior_coordinate_rank_proposal"], fit_protocol=source(PROTOCOL),
        measured_points=len(measured), hypotheses=reports, assessed_training_quantities_only=True,
        old_independent_angle_and_T80_holdouts_opened=False, S_trajectories_run=0,
        release_authority=False, G4_pass=False))
    print("H22_STATIC_CURVATURE_HYPOTHESIS_CHECKED", result, flush=True)
    guard()


if __name__ == "__main__":
    main()
