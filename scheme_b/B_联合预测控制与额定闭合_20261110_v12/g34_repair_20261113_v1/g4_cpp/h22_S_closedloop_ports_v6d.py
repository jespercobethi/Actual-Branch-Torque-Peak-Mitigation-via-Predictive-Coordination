"""Bind the V6d-Full-10A native loss (kernel v3: T-PCHIP) and static field law to the H22 contact plant.

Strictly additive v6d port: preserves v1, v6, v6b, v6c and all historical files untouched.
Uses contact_port_v3/g4_h22_contact_cycle_v3.dll (g4_signed_loss_kernel_v3.h) and validates
h22_S_loss_grid_validation_v6d.json + h22_S_loss_grid_before_holdout_v6d.json (816 grid + 4 refine = 820 training receipts).
"""
from dataclasses import dataclass
import math
from pathlib import Path
import sys

import numpy as np
from scipy.linalg import expm

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "g4")]

from g4_backend import I, NativePlant, array, model_dict, ptr
from g4_cpp_common import guard, read
from g4_fourway_driver_v2 import Plant
from g4_loss_backend import NativeDissipativePlant
from g4_native_queue_runner_v3 import check_sources, source
from g4_nominal_cache_fullH_v1 import build_nominal_cache, spec_dict
from g4_signed_loss_backend_v1 import SignedLossSpec, canonical_hash
from h22_contact_loss_port_v1 import binding
from h22_contact_loss_port_v3 import LAW_V3
from h22_S_nominal_binding_v1 import OUT as NOMINAL_PROOF
from h22_S_static_model_recover_v2 import SCORE as STATIC_SCORE, sealed_authority


@dataclass(frozen=True)
class QualifiedH22V6d:
    field: dict
    loss_spec: SignedLossSpec
    sources: dict


class NativeSignedLossV3:
    """Explicit v3 kernel wrapper (same C ABI as NativeSignedLoss, bound to kernel v3 T-PCHIP law)."""

    def __init__(self, backend, spec, *, allow_qualified=False):
        self.backend = backend
        self.spec = spec
        self.handle = None
        if not isinstance(spec, SignedLossSpec) or spec.low_speed_law != LAW_V3:
            raise ValueError("EXPLICIT_SIGNED_LOSS_V3_SPEC_REQUIRED")
        if spec.physical_dynamic_map_accepted and not allow_qualified:
            raise ValueError("PHYSICAL_GRID_RELEASE_NOT_IMPLEMENTED_WITHOUT_NATIVE_ACCEPTANCE")
        self.content_sha256 = canonical_hash(spec.to_dict())
        axes = [array(v) for v in (spec.temperatures_C, spec.id_A, spec.iq_A, spec.omega_rad_s)]
        if any(a.ndim != 1 for a in axes):
            raise ValueError("LOSS_AXES_MUST_BE_VECTORS")
        dims = np.array([a.size for a in axes], dtype=np.int32)
        supported = array(spec.values_W, tuple(dims) + (3,))
        self.handle = backend.lib.g4_loss_create_signed(
            dims.ctypes.data_as(I),
            ptr(np.concatenate(axes)),
            ptr(supported),
            spec.regularization_rad_s,
        )
        if not self.handle:
            raise ValueError(backend.error())

    def close(self):
        if self.handle:
            self.backend.lib.g4_loss_destroy(self.handle)
            self.handle = None

    def __del__(self):
        self.close()

    def evaluate(self, T, id_A, iq_A, omega_rad_s):
        z = array([T, id_A, iq_A, omega_rad_s])
        out = np.zeros(4)
        self.backend.check(self.backend.lib.g4_loss_evaluate(self.handle, ptr(z), ptr(out)))
        return out


def qualify():
    from h22_S_dynamic_loss_experiment_v6d import (
        COMPONENTS, GRID, LOCK as LOSS_LOCK, PLAN as LOSS_PLAN, RESULT as LOSS_SCORE,
    )
    guard()
    locked_field, field = sealed_authority()
    static, loss, grid, protocol, nominal = map(read, (
        STATIC_SCORE, LOSS_SCORE, LOSS_LOCK, LOSS_PLAN, NOMINAL_PROOF,
    ))
    if not (static["static_map_accepted_inside_original_task_current_domain"] and
            loss["conditional_dynamic_loss_accepted"]):
        raise ValueError("H22_NATIVE_MAP_QUALIFICATION_REQUIRED")
    assert static["law"] == locked_field and static["tested_static"] == 141
    assert loss["model"] == source(LOSS_LOCK) and len(loss["independent_native_receipts"]) == 8
    assert grid["manifest"] == source(LOSS_PLAN) and len(grid["training_receipts"]) == 820
    assert nominal["static_candidate"] == locked_field
    assert grid["ready_for_independent_native_points"] and not grid["blind_outcomes_opened"]
    assert tuple(grid["components"]) == COMPONENTS and tuple(map(tuple, grid["axes"])) == GRID
    assert canonical_hash(grid["loss_W"]) == grid["field_values_hash"]
    check_sources([
        static["native_points"],
        *loss["independent_native_receipts"],
        *grid["training_receipts"],
        *protocol["source_manifest"],
    ])
    labels = dict(
        static_score=source(STATIC_SCORE),
        static_coefficients=locked_field,
        dynamic_score=source(LOSS_SCORE),
        dynamic_coefficients=source(LOSS_LOCK),
        nominal_registry=source(NOMINAL_PROOF),
        backend=protocol["compiled_signed_loss_evaluator"],
        loss_kernel_law=LAW_V3,
    )
    axes = (*GRID[:3], tuple(r * math.pi / 30 for r in GRID[-1]))
    W = array(grid["loss_W"], tuple(map(len, axes)) + (3,))
    W.setflags(write=False)
    spec = SignedLossSpec(
        *axes, W, grid["regularization_rad_s"], labels,
        physical_dynamic_map_accepted=True, low_speed_law=LAW_V3,
    )
    return QualifiedH22V6d(field["numerical_model"], spec, labels)


class QualifiedNativeLossV6d(NativeSignedLossV3):
    def __init__(self, backend, authority):
        self.handle = None
        if not isinstance(authority, QualifiedH22V6d) or not authority.loss_spec.physical_dynamic_map_accepted:
            raise ValueError("H22_NATIVE_MAP_QUALIFICATION_REQUIRED")
        if authority.sources["backend"]["sha256"] != backend.sha256:
            raise ValueError("H22_SIGNED_BACKEND_HASH_MISMATCH")
        super().__init__(backend, authority.loss_spec, allow_qualified=True)


class QualifiedContactPlantV6d(NativeDissipativePlant):
    def __init__(self, backend, plant, authority, half_gap_rad):
        self.handle = None
        self.backend, self.contract = backend, plant
        self.base = NativePlant(backend, plant)
        self.loss = QualifiedNativeLossV6d(backend, authority)
        self.handle = backend.lib.g4_loss_plant_create(
            self.base.handle, self.loss.handle, self.loss.handle, self.loss.handle,
        )
        if not self.handle:
            raise ValueError(backend.error())
        binding(backend, self, half_gap_rad)


def contact_torques(x, k, c, N, half_gap):
    x = np.asarray(x)
    angle = x[..., [0, 4, 8]] / N - x[..., 12, None]
    rate = x[..., [1, 5, 9]] / N - x[..., 13, None]
    side = np.sign(angle)
    contact = np.maximum(np.abs(angle) - half_gap, 0)
    return np.where(contact > 0, side * np.maximum(k * contact + c * side * rate, 0), 0)


def build_contact_cache(spec, authority, backend):
    engine = build_nominal_cache(spec, backend)
    payload = spec_dict(spec)
    loss_specs = [authority.loss_spec.to_dict()] * 3
    key = canonical_hash(dict(nominal_spec=payload, nominal_losses=loss_specs))
    plant = Plant(
        spec.motors, spec.rotor_J, spec.b, spec.N, spec.k, spec.c, spec.Jbeta, spec.bbeta, spec.bus_V,
        "NOMINAL_RESOURCES", canonical_hash([model_dict(m) for m in spec.motors]), spec.motor_design_id, key,
        "NOMINAL_ONLY", "NO_ACTUAL_STATE_OR_PROFILE",
    )
    native = QualifiedContactPlantV6d(backend, plant, authority, spec.contact_half_gap_rad)
    try:
        z = array(spec.operating_state20, (20,))
        V = np.zeros((3, 2))
        T = np.full(3, spec.PM_temperature_C)
        Tw = np.full(3, spec.winding_temperature_C)

        def correction(x):
            out = np.zeros(20)
            out[:14] = native.rhs(x[:14], V, 0, T, Tw=Tw)[0] - native.base.rhs(x[:14], V, 0, T, Tw=Tw)[0]
            return out

        f = np.asarray(engine["f0_20"]) + correction(z)
        assert np.max(np.abs(f)) < 1e-5, f
        A = np.asarray(engine["A20"])
        for j, h in enumerate(engine["finite_difference_steps"]):
            v = np.zeros(20)
            v[j] = h
            A[:, j] += (correction(z + v) - correction(z - v)) / (2 * h)
        block = np.zeros((25, 25))
        block[:20, :20] = A
        block[:20, 20:23] = engine["B20x3"]
        block[:20, 23] = engine["E20"]
        block[:20, 24] = f
        F = [expm(block * t) for t in spec.nodes_s]
        _, trace = native.rhs(z[:14], V, 0, T, Tw=Tw)
        independent = contact_torques(
            z, np.asarray(spec.k), np.asarray(spec.c),
            np.asarray(spec.N), np.asarray(spec.contact_half_gap_rad),
        )
        assert np.max(np.abs(independent - trace["actual_branch_torque_Nm"])) < 1e-8
    finally:
        native.close()
    engine.update(
        schema="B_H22_CONTACT_AND_NATIVE_SIGNED_LOSS_LOCAL_CACHE_V3_V6DGOLD",
        nominal_input=payload,
        nominal_spec_sha256=canonical_hash(payload),
        nominal_model_sha256=key,
        passive_loss_specs=loss_specs,
        passive_loss_model_sha256=[canonical_hash(q) for q in loss_specs],
        A20=A.tolist(),
        f0_20=f.tolist(),
        Phi=[v[:20, :20].tolist() for v in F],
        Gamma_iqref=[v[:20, 20:23].tolist() for v in F],
        Gamma_load=[v[:20, 23].tolist() for v in F],
        drift=[v[:20, 24].tolist() for v in F],
        passive_losses_enter_nominal_prediction=True,
        contact_law_enters_nominal_prediction=True,
        local_contact_output=True,
        G4_pass=False,
        formal_G4_cache_accepted=False,
    )
    engine.pop("content_sha256")
    engine["content_sha256"] = canonical_hash(engine)
    return engine
