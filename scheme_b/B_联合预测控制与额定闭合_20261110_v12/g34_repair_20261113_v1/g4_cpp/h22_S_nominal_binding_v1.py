"""Bind the H22 coenergy candidate, gear and original task resources."""
from dataclasses import dataclass
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq

from g4_cpp_common import D34, EVIDENCE, REPORTS, guard, read, utc, write_new
from g4_backend import NativeMap, Backend, model_from_dict
from g4_actor_port_v2 import matched_pi_gains
from g4_nominal_cache_fullH_v1 import NominalSpec, spec_dict
from g4_native_queue_runner_v3 import check_sources, source
from h22_fullsuite_new_location_v1 import NEW, PLAN, LAYOUT, TASKS, shared_placement
from h22_S_static_model_recover_v2 import sealed_authority


CPP_RECEIPT = NEW / "S_release/contact_port_v1/compile_receipt.json"
EXOGENOUS = EVIDENCE / "g4_dc_export_v4_20261118c_matlab_receipt.json"
NOMINAL_SOURCE = REPORTS / "g4_port_regression_v2_20261113a_software_regression.json"
OUT = NEW / "S_release/h22_S_nominal_equilibrium_preflight_v1.json"
LOAD_NM = 180000.0


@dataclass(frozen=True)
class ContactNominalSpec(NominalSpec):
    contact_half_gap_rad: tuple = (0., 0., 0.)


def note_original_data():
    data = read(EXOGENOUS)
    assert data["D_C_profile_export_pass"] and data["actual_exit_code"] == 0
    expected = {"development":32, "calibration":24}
    verified = {}
    for stage in data["stages"]:
        name = stage["stage"]
        assert stage["count"] == expected[name]
        check_sources([stage["manifest"]])
        manifest = read(stage["manifest"]["path"])
        assert len(manifest["cases"]) == expected[name] and not manifest["formal_V_or_S_generated"]
        check_sources(ref for c in manifest["cases"] for ref in (c["raw"],c["metadata"]))
        verified[name] = dict(count=stage["count"], signed_profiles=stage["manifest"])
    assert set(verified) == set(expected)
    return dict(export_receipt=source(EXOGENOUS), verified=verified)


def mechanical_parameters():
    gear = read(LAYOUT)
    footprint = shared_placement()
    assert footprint == read(PLAN)["actual_geometric_placement"]
    assert gear["mechanical_screen"]["total_ratio"] == 600
    a = gear["gear_pinions_blank_and_rotating_rim_inertia"]
    ring = a["ring"]["own_rotation_polar_inertia_kg_m2"]
    pinion = a["single_pinion"]["own_rotation_polar_inertia_kg_m2"] / 80**2
    half_gap = math.radians(gear["mesh_and_backlash"]["bounded_total_reversal_travel_deg"])/2
    report = read(NOMINAL_SOURCE)
    path = Path(report["policies"][0]["raw_directory"]).parent/"old_linear_nominal_cache_new_full20.json"
    mechanical = read(path)["nominal_input"]
    assert mechanical["N"] == [600.,600.,600.] and mechanical["bus_V"] == 200.
    assert 0 < half_gap < .001 and 0 < ring < 4000 and 0 < pinion < .001
    return mechanical, dict(legacy_nominal_reference=source(path), geometry=source(LAYOUT),
        gap_half_rad=half_gap, ring_at_blade_kg_m2=ring, pinion_reflected_at_rotor_kg_m2=pinion,
        positions=footprint)


def equilibrium(T, lock, nominal, gear, backend):
    m = model_from_dict(lock["numerical_model"])
    p = read(TASKS)["same_resource_contract"]
    assert p["phase_peak_current_command_A"] == 80 and p["nominal_bus_V"] == nominal["bus_V"]
    models = (m,)*3
    kp,ki,wc = matched_pi_gains(models,backend,T,T)
    state = np.zeros(20)
    currents = np.zeros(3)
    target = LOAD_NM/3
    native = NativeMap(backend,m)
    try:
        for j,(ratio,k) in enumerate(zip(nominal["N"],nominal["k"],strict=True)):
            theta = ratio*(gear["gap_half_rad"]+target/k)
            def error(q):
                torque = native.electrical_rhs((0,q),(0,0),m.pole_pairs*theta,T,0)["torque_Nm"]
                return torque-target/ratio
            assert error(-80) < 0 < error(80)
            iq = brentq(error,-80,80,xtol=1e-11)
            assert abs(error(iq)) < 1e-8
            R = m.Rs20*(1+m.alpha_R*(T-20))
            state[4*j] = theta
            state[4*j+3] = currents[j] = iq
            state[15+2*j] = R*iq
        assert np.max(np.abs(state[14:])) < nominal["bus_V"]/math.sqrt(3)
    finally:
        native.close()
    rotor_j = m.metadata["geometry"]["rotor_inertia_kg_m2"]
    assert rotor_j > 0 and not math.isclose(rotor_j,nominal["rotor_J"][0])
    jg = gear["pinion_reflected_at_rotor_kg_m2"]
    jb = nominal["Jbeta"]+gear["ring_at_blade_kg_m2"]
    spec = ContactNominalSpec(m.metadata["geometry"]["design_id"],models,(rotor_j+jg,)*3,
        tuple(nominal["b"]),tuple(nominal["N"]),tuple(nominal["k"]),tuple(nominal["c"]),
        jb,nominal["bbeta"],nominal["bus_V"],T,T,kp,ki,tuple(state),tuple(currents),LOAD_NM,
        tuple(nominal["nodes_s"]),contact_half_gap_rad=(gear["gap_half_rad"],)*3)
    return spec, dict(T_C=T, current_iq_A=currents.tolist(), common_PI_bandwidth_rad_s=list(wc),
                      common_nominal_branch_torque_Nm=target, applied_bus_V_nominal=spec.bus_V)


def preflight():
    guard()
    field, lock = sealed_authority()
    mechanical, gear = mechanical_parameters()
    compile_receipt = read(CPP_RECEIPT)
    assert compile_receipt["actual_exit_code"] == 0
    check_sources([compile_receipt["dll"]])
    backend = Backend(compile_receipt["dll"]["path"])
    p = read(TASKS)
    temperatures = p["temperatures"]["development_C"]
    assert temperatures == p["temperatures"]["calibration_C"] == [40.,100.]
    rows = []
    for T in temperatures:
        spec, detail = equilibrium(T,lock,mechanical,gear,backend)
        rows.append(dict(detail, nominal_spec=spec_dict(spec)))
    exogenous = note_original_data()
    write_new(OUT, dict(utc=utc(), implementation=source(Path(__file__)), static_candidate=field,
        protocol=source(TASKS), compiled_receipt=source(CPP_RECEIPT), verified_exogenous=exogenous,
        gear_sources=gear, operating_sections=rows,
        public_controller_inputs=["raw14","reference2","received3"],
        original_task_absolute_80A_reports=True, equipment_22kW_rating_not_a_new_task_bus=True,
        velocity_and_load_profile_sources_private=True,
        dynamic_loss_based_predictor_not_built_here=True, original_cases_solved=0, G4_pass=False))
    guard()
    print("H22_CONTACT_NOMINAL_EQUILIBRIA_PREPARED", [r["current_iq_A"] for r in rows], OUT, flush=True)


if __name__ == "__main__":
    preflight()
