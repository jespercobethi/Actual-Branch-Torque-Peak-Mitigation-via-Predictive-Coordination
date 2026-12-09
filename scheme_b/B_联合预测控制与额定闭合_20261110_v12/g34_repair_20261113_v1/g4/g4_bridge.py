"""New, non-mutating G4 interface for finite G2 evidence.

This module deliberately does not create a constant-Ld/Lq closed-loop model.
All exports retain the distinction between frozen Mf and finite-point Md.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import struct
from typing import Sequence

ROOT = Path("D:/方案B：电机参数化设计与实际支路转矩峰值约束协调/B_联合预测控制与额定闭合_20261110_v12")
HERE = Path(__file__).resolve().parent
WORK = Path("E:/B_G34_20261113_v1/g4")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_new_json(path, value):
    path = Path(path)
    if path.drive.upper() not in ("D:", "E:"):
        raise ValueError("G4 outputs must be on D or E")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def finite_vector(value: Sequence[float], size: int):
    if len(value) != size:
        raise ValueError(f"Expected {size} values")
    result = tuple(float(x) for x in value)
    if not all(math.isfinite(x) for x in result):
        raise ValueError("Nonfinite public input")
    return result


def public_frame(raw14, reference2, received3):
    """The unchanged semantic boundary; no actual/future fields accepted."""
    return {
        "raw14": finite_vector(raw14, 14),
        "reference2": finite_vector(reference2, 2),
        "received3": finite_vector(received3, 3),
    }


def read_mf_header(path):
    with Path(path).open("rb") as f:
        if f.read(8) != b"B4SIM001":
            raise ValueError("Wrong frozen input magic")
        n, no, sub, pg, nm, nw = struct.unpack("<6I", f.read(24))
        dt = struct.unpack("<d", f.read(8))[0]
        true = struct.unpack("<31d", f.read(31 * 8))
        params = struct.unpack("<" + str(pg) + "d", f.read(pg * 8))
    return {
        "source": str(path), "source_sha256": sha256(path),
        "n": n, "outer_n": no, "substeps": sub,
        "PG_COUNT": pg, "model_count": nm, "windows": nw, "dt_s": dt,
        "actual": {
            **{name: list(true[3*i:3*i+3]) for i, name in enumerate(
                ("Rs", "Ld", "Lq", "psi", "J", "b", "N", "k", "c"))},
            **dict(zip(("pole_pairs", "Jbeta", "bbeta", "Udc"), true[27:])),
        },
        "nominal": {
            **{name: list(params[start:start+3]) for name, start in
               (("N", 0), ("J", 3), ("k", 6), ("c", 9), ("b", 12),
                ("psi", 15), ("Ld", 18), ("Lq", 21), ("Kt", 24), ("Imax", 27))},
            "pole_pairs": params[50], "Udc": params[51],
        },
    }


def source_verification():
    active = read_json(ROOT / "config/active_G2_design_current.json")
    model = read_json(active["model_json"])
    active_checks = {
        "model": sha256(active["model_json"]) == active["model_sha256"],
        "mat": sha256(active["model_mat"]) == active["mat_sha256"],
        "certificate": sha256(active["certificate"]) == active["certificate_sha256"],
    }
    protected = read_json(ROOT / "evidence/g2_em_repair_20261113_v1/protected_G1.json")
    frozen = read_json(ROOT / "evidence/g1_reverse_repair_20261112_v36/frozen_policy.json")
    protected_checks = [dict(q, unchanged=sha256(q["path"]) == q["sha256"])
                        for q in protected["files"]]
    frozen_checks = [dict(q, unchanged=sha256(q["path"]) == q["sha256"])
                     for q in frozen["source_files"]]
    if not all(active_checks.values()) or not all(q["unchanged"] for q in protected_checks + frozen_checks):
        raise ValueError("Frozen evidence mismatch; fail closed")
    return active, model, {
        "active_G2_hashes": active_checks,
        "G1_six_protected_files": protected_checks,
        "G1_frozen_policy_sources": frozen_checks,
        "G2_full_9045_manifest_audit_owned_by_root": True,
    }


def finite_bundle(active, model):
    rotating = []
    for group in model["rotating_sampled_capabilities"]:
        r = group["rated"]
        rotating.append({
            "temperature_C": group["temperature_C"], "id_A": 0,
            "iq_A": r["current_dq_A"], "speed_rpm": 200,
            "quantities": r["independently_recomputed"],
            "raw_csv": r["raw_csv"], "raw_csv_sha256": r["raw_csv_sha256"],
        })
    return {
        "schema": "B_G4_FINITE_MODEL_BRIDGE_V1",
        "design_id": model["design_id"],
        "evidence_class": "FINITE_VERIFIED_NUMERICAL_POINTS_NOT_FULL_DYNAMIC_MAP",
        "source_model": active["model_json"], "source_sha256": active["model_sha256"],
        "electrical_units": model["electrical_units"],
        "definition": model["definition"],
        "resistance": {"Rs20_phase_ohm": model["Rs_phase_20C_ohm"],
                       "law": model["resistance_law"]},
        "temperature_groups": model["temperature_parameter_groups"],
        "static_points": model["static_dq_points"],
        "rotating_points": rotating,
        "rotor_inertia_kg_m2": model["rotor_inertia_geometric_kg_m2"],
        "modeled_masses_kg": model["modeled_component_masses_kg"],
        "loss_mapping": {"Cu": "1.5*Rs(T)*(id^2+iq^2), including assumed end turns",
                         "core_and_PM": "finite rotating samples only; no continuous map",
                         "mechanical": "requires explicit duty/cooling binding; not identified"},
        "thermal_model_binding": None,
        "Mf_replacement_permitted": False,
        "legacy_constant_LdLq_conversion_permitted": False,
        "global_dynamic_interpolation_validated": False,
        "unseen_temperature_or_current_or_speed_extrapolation_permitted": False,
        "G4_formal_release": False,
    }


def sampled_static(bundle, temperature_C, id_A, iq_A):
    matches = [p for p in bundle["static_points"]
               if p["mesh_level"] == 3 and p["temperature_C"] == temperature_C
               and p["id_A"] == id_A and p["iq_A"] == iq_A]
    if len(matches) != 1:
        raise ValueError("UNSUPPORTED_STATE: interpolation/extrapolation is unvalidated")
    return matches[0]


def local_dq_derivative(Rs, pole_pairs, flux_d, flux_q, matrix, id_A, iq_A, vd, vq, omega):
    """Algebraic interface only. Callers own local map and state validity."""
    a, b = matrix[0]
    c, d = matrix[1]
    det = a*d-b*c
    if not all(math.isfinite(x) for x in (Rs, pole_pairs, flux_d, flux_q, a,b,c,d,id_A,iq_A,vd,vq,omega)):
        raise ValueError("Nonfinite local model")
    if Rs <= 0 or pole_pairs <= 0 or a <= 0 or d <= 0 or det <= 0:
        raise ValueError("Nonphysical local model")
    we = pole_pairs*omega
    rd = vd-Rs*id_A+we*flux_q
    rq = vq-Rs*iq_A-we*flux_d
    return ((d*rd-b*rq)/det, (-c*rd+a*rq)/det,
            1.5*pole_pairs*(flux_d*iq_A-flux_q*id_A),
            1.5*Rs*(id_A*id_A+iq_A*iq_A))


def formal_gate(protocol):
    """Release gate. A passing software probe is never sufficient."""
    errors = []
    motors = protocol.get("motors", {})
    for name in ("M_ref", "M_new"):
        motor = motors.get(name) or {}
        for key in ("G2_pass", "G3_conditional_pass", "full_task_dynamic_map_validated"):
            if motor.get(key) is not True:
                errors.append(f"{name}.{key}")
        for key in ("design_id", "model_content_sha256", "resource_contract_sha256"):
            if not motor.get(key):
                errors.append(f"{name}.{key}")
    r, n = motors.get("M_ref") or {}, motors.get("M_new") or {}
    if not r.get("model_content_sha256") or r.get("model_content_sha256") == n.get("model_content_sha256"):
        errors.append("distinct_motor_models_required")
    if not r.get("resource_contract_sha256") or r.get("resource_contract_sha256") != n.get("resource_contract_sha256"):
        errors.append("same_resource_contract_required")
    for key in ("four_combinations_equal_tuning_budget_frozen", "task_physics_and_gates_frozen",
                "seeds_frozen_before_formal_outcomes", "independent_80_tasks_sealed",
                "original_information_contract_verified", "all_actual_protection_metrics_defined"):
        if protocol.get(key) is not True:
            errors.append(key)
    return {"formal_release": not errors, "missing_requirements": errors,
            "G4_pass": False, "real_thermal_rating_pass": False}
