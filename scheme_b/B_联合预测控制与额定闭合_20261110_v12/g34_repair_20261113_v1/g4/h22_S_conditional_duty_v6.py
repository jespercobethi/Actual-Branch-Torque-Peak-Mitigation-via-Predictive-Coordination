"""Check the H22 six-second switched duty with the measured signed loss map."""
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import BASE, guard, read, utc
from g3_envelopes import orbit
from g4_native_queue_runner_v3 import check_sources, source, write_new
from h22_hot_point_thermal_transient_v1 import MODELS, full_network
from h22_S_dynamic_loss_experiment_v6 import LOCK, PLAN, RESULT, GRID, COMPONENTS
from h22_fullsuite_new_location_v1 import NEW


OUT = NEW/"thermal/h22_S_signed_conditional_duty_v1.json"
SAMPLER = BASE/"G1_控制性能修复_20261109_v3/source_g0/dependency/week3_matlab/+bweek3/sample.m"
NOMINAL = NEW/"S_release/h22_S_nominal_equilibrium_preflight_v1.json"
MODEL = next(q for q in MODELS if q["name"] == "jacket_with_potted_endcaps_B")
TEMPERATURE_LIMIT_C = 115.


def evaluate():
    guard()
    score, grid, manifest = map(read,(RESULT,LOCK,PLAN))
    assert score["model"] == source(LOCK) and grid["manifest"] == source(PLAN)
    assert score["conditional_dynamic_loss_accepted"] and tuple(grid["components"]) == COMPONENTS
    check_sources(grid["training_receipts"]+score["independent_native_receipts"])
    native = [read(r["path"])["case"] for r in grid["training_receipts"]+score["independent_native_receipts"]]
    assert len(native) == 444
    rows = [c["samples"] for c in native]
    stator = 1.05*max(p["stator_core_W"]["maximum"] for p in rows)
    rotor_pm = 1.05*max(p["rotor_core_W"]["maximum"]+p["PM_eddy_W"]["maximum"] for p in rows)
    n = read(NOMINAL)["operating_sections"][0]["nominal_spec"]
    # The existing copper factor is already 1.10. The independent original
    # S/V sample uses Rs ±10%, b ±30%.
    sampler = SAMPLER.read_text(encoding="utf-8-sig")
    assert "'b',.3,'Rs',.1" in sampler and "friction_factor" not in sampler
    current_bound = math.hypot(max(map(abs,GRID[1])),max(map(abs,GRID[2])))
    speed_bound = max(map(abs,GRID[3]))*math.pi/30
    viscous = 1.30*max(n["b"])*speed_bound**2
    # All three phase magnitudes are bounded by this dq magnitude. Reuse the
    # equal phase thermal discretization with the corresponding conservative RMS.
    equivalent_peak = math.sqrt(2)*current_bound
    q = (stator,rotor_pm,viscous)
    results = []
    for source_node in (1,2):
        group = []
        for spacing,dt in ((.0006,1.),(.0003,.5)):
            K,C,P = full_network(spacing,MODEL,equivalent_peak,q,source_node)
            a = orbit(K,C,P,dt)
            correction = MODEL["boundary_C"]-40.
            periodic = a["certified_discrete_spatial_periodic_upper_C"]+correction
            hot = periodic+max(0.,100.-(a["periodic_start_min_C"]+correction))
            group.append(dict(spacing_m=spacing,dt_s=dt,heat_node=source_node,
                              exact_with_intersample_upper_C=periodic,hot_start_upper_C=hot,
                              time_integrator_error_C=a["BE_vs_exact_max_difference_C"],
                              modal_energy_residual_W=a["BE_energy_residual_W"]))
        results.append(group)
    peak = max(h["hot_start_upper_C"] for rows in results for h in rows)
    qualified = all(max(abs(p[0][m]-p[1][m]) for m in
                    ("exact_with_intersample_upper_C","hot_start_upper_C")) <= 1 and
                    max(x["time_integrator_error_C"] for x in p) <=1 for p in results)
    qualification = qualified and peak <= TEMPERATURE_LIMIT_C
    write_new(OUT,dict(utc=utc(), dynamic_loss_score=source(RESULT), coefficient_lock=source(LOCK),
        nominal=source(NOMINAL), uncertainty_source=source(SAMPLER), implementation=source(Path(__file__)),
        duty_s=[6,54], cold_boundary_C=MODEL["boundary_C"], initial_hot_C=100., assumed_limit_C=TEMPERATURE_LIMIT_C,
        cooling_configuration=MODEL, loss_bound_sampled_W=list(q), phase_current_abs_bound_A=current_bound,
        field_speed_bound_rad_s=speed_bound, worst_hot_start_upper_C=peak,
        time_and_mesh_pass=qualified, conditional_S_thermal_screen_pass=qualification,
        mean_loss_law_and_sampled_envelope_only=True, real_hardware_thermal_certified=False, G4_pass=False))
    guard()
    print("H22_CONDITIONAL_6S_54S", qualification, peak, OUT, flush=True)
    if not qualification:
        raise SystemExit("H22 S thermal screen failed")


if __name__ == "__main__":
    evaluate()
