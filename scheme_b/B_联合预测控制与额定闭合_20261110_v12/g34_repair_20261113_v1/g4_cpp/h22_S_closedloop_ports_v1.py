"""Bind the conditionally qualified native loss/field law to the H22 contact plant."""
from dataclasses import dataclass
from pathlib import Path
import math

import numpy as np
from scipy.linalg import expm

from g4_backend import I, NativePlant, array, model_dict, ptr
from g4_cpp_common import guard, read
from g4_fourway_driver_v2 import Plant
from g4_loss_backend import NativeDissipativePlant
from g4_native_queue_runner_v3 import check_sources, source
from g4_nominal_cache_fullH_v1 import build_nominal_cache, predict, spec_dict
from g4_signed_loss_backend_v1 import NativeSignedLoss, SignedLossSpec, canonical_hash
from h22_contact_loss_port_v1 import binding
from h22_S_dynamic_loss_experiment_v5 import (
    COMPONENTS, GRID, LOCK as LOSS_LOCK, PLAN as LOSS_PLAN, RESULT as LOSS_SCORE,
)
from h22_S_nominal_binding_v1 import OUT as NOMINAL_PROOF
from h22_S_static_model_recover_v2 import SCORE as STATIC_SCORE, sealed_authority


@dataclass(frozen=True)
class QualifiedH22:
    field: dict
    loss_spec: SignedLossSpec
    sources: dict


def qualify():
    guard()
    locked_field, field = sealed_authority()
    static, loss, grid, protocol, nominal = map(read, (
        STATIC_SCORE, LOSS_SCORE, LOSS_LOCK, LOSS_PLAN, NOMINAL_PROOF))
    if not (static["static_map_accepted_inside_original_task_current_domain"] and
            loss["conditional_dynamic_loss_accepted"]):
        raise ValueError("H22_NATIVE_MAP_QUALIFICATION_REQUIRED")
    assert static["law"] == locked_field and static["tested_static"] == 141
    assert loss["model"] == source(LOSS_LOCK) and len(loss["independent_native_receipts"]) == 8
    assert grid["manifest"] == source(LOSS_PLAN) and len(grid["training_receipts"]) == 52
    assert nominal["static_candidate"] == locked_field
    assert grid["ready_for_independent_native_points"] and not grid["blind_outcomes_opened"]
    assert tuple(grid["components"]) == COMPONENTS and tuple(map(tuple,grid["axes"])) == GRID
    assert canonical_hash(grid["loss_W"]) == grid["field_values_hash"]
    check_sources([static["native_points"], grid["rotated_anchor"], *loss["independent_native_receipts"],
                   *grid["training_receipts"], *protocol["source_manifest"]])
    labels = dict(static_score=source(STATIC_SCORE), static_coefficients=locked_field,
                  dynamic_score=source(LOSS_SCORE), dynamic_coefficients=source(LOSS_LOCK),
                  nominal_registry=source(NOMINAL_PROOF), backend=protocol["compiled_signed_loss_evaluator"])
    axes = (*GRID[:3],tuple(r*math.pi/30 for r in GRID[-1]))
    W = array(grid["loss_W"],tuple(map(len,axes))+(3,))
    W.setflags(write=False)
    spec = SignedLossSpec(*axes,W,grid["regularization_rad_s"],labels,physical_dynamic_map_accepted=True)
    return QualifiedH22(field["numerical_model"],spec,labels)


class QualifiedNativeLoss(NativeSignedLoss):
    def __init__(self, backend, authority):
        self.handle = None
        if not isinstance(authority,QualifiedH22) or not authority.loss_spec.physical_dynamic_map_accepted:
            raise ValueError("H22_NATIVE_MAP_QUALIFICATION_REQUIRED")
        if authority.sources["backend"]["sha256"] != backend.sha256:
            raise ValueError("H22_SIGNED_BACKEND_HASH_MISMATCH")
        self.backend = backend
        self.spec = authority.loss_spec
        self.content_sha256 = canonical_hash(self.spec.to_dict())
        axes = [array(v) for v in (self.spec.temperatures_C,self.spec.id_A,self.spec.iq_A,self.spec.omega_rad_s)]
        assert all(v.ndim == 1 for v in axes)
        dims = np.array([v.size for v in axes],dtype=np.int32)
        values = array(self.spec.values_W,tuple(dims)+(3,))
        self.handle = backend.lib.g4_loss_create_signed(dims.ctypes.data_as(I),ptr(np.concatenate(axes)),
                                                        ptr(values),self.spec.regularization_rad_s)
        if not self.handle:
            raise ValueError(backend.error())


class QualifiedContactPlant(NativeDissipativePlant):
    def __init__(self, backend, plant, authority, half_gap_rad):
        self.handle = None
        self.backend, self.contract = backend, plant
        self.base = NativePlant(backend,plant)
        self.loss = QualifiedNativeLoss(backend,authority)
        self.handle = backend.lib.g4_loss_plant_create(self.base.handle,self.loss.handle,self.loss.handle,self.loss.handle)
        if not self.handle:
            raise ValueError(backend.error())
        binding(backend,self,half_gap_rad)


def contact_torques(x, k, c, N, half_gap):
    x = np.asarray(x)
    angle = x[..., [0,4,8]]/N-x[...,12,None]
    rate = x[..., [1,5,9]]/N-x[...,13,None]
    side = np.sign(angle)
    contact = np.maximum(np.abs(angle)-half_gap,0)
    return np.where(contact>0, side*np.maximum(k*contact+c*side*rate,0),0)


def physical_prediction_angles(virtual_branch, blade, measured, half_gap):
    virtual_deflection = virtual_branch - blade
    measured_inside_gap = np.clip(measured, -half_gap, half_gap)
    relative = np.where(virtual_deflection != 0,
                        virtual_deflection + np.sign(virtual_deflection)*half_gap,
                        measured_inside_gap)
    return np.where(half_gap==0,virtual_branch,blade+relative)


def build_contact_cache(spec, authority, backend):
    engine = build_nominal_cache(spec,backend)
    payload = spec_dict(spec)
    loss_specs = [authority.loss_spec.to_dict()]*3
    key = canonical_hash(dict(nominal_spec=payload,nominal_losses=loss_specs))
    plant = Plant(spec.motors,spec.rotor_J,spec.b,spec.N,spec.k,spec.c,spec.Jbeta,spec.bbeta,spec.bus_V,
        "NOMINAL_RESOURCES",canonical_hash([model_dict(m) for m in spec.motors]),spec.motor_design_id,key,
        "NOMINAL_ONLY","NO_ACTUAL_STATE_OR_PROFILE")
    native = QualifiedContactPlant(backend,plant,authority,spec.contact_half_gap_rad)
    try:
        z = array(spec.operating_state20,(20,))
        V = np.zeros((3,2))
        T = np.full(3,spec.PM_temperature_C)
        Tw = np.full(3,spec.winding_temperature_C)
        def correction(x):
            # Branch and iron drag corrections affect mechanics at any voltage.
            out = np.zeros(20)
            out[:14] = native.rhs(x[:14],V,0,T,Tw=Tw)[0]-native.base.rhs(x[:14],V,0,T,Tw=Tw)[0]
            return out
        f = np.asarray(engine["f0_20"])+correction(z)
        assert np.max(np.abs(f))<1e-5, f
        A = np.asarray(engine["A20"])
        for j,h in enumerate(engine["finite_difference_steps"]):
            v = np.zeros(20)
            v[j] = h
            A[:,j] += (correction(z+v)-correction(z-v))/(2*h)
        block = np.zeros((25,25))
        block[:20,:20] = A
        block[:20,20:23] = engine["B20x3"]
        block[:20,23] = engine["E20"]
        block[:20,24] = f
        F = [expm(block*t) for t in spec.nodes_s]
        _, trace = native.rhs(z[:14],V,0,T,Tw=Tw)
        independent = contact_torques(z,np.asarray(spec.k),np.asarray(spec.c),
                                     np.asarray(spec.N),np.asarray(spec.contact_half_gap_rad))
        assert np.max(np.abs(independent-trace["actual_branch_torque_Nm"]))<1e-8
    finally:
        native.close()
    engine.update(schema="B_H22_CONTACT_AND_NATIVE_SIGNED_LOSS_LOCAL_CACHE_V1",
        nominal_input=payload,nominal_spec_sha256=canonical_hash(payload),nominal_model_sha256=key,
        passive_loss_specs=loss_specs,passive_loss_model_sha256=[canonical_hash(q) for q in loss_specs],
        A20=A.tolist(),f0_20=f.tolist(),Phi=[v[:20,:20].tolist() for v in F],
        Gamma_iqref=[v[:20,20:23].tolist() for v in F],Gamma_load=[v[:20,23].tolist() for v in F],
        drift=[v[:20,24].tolist() for v in F],passive_losses_enter_nominal_prediction=True,
        contact_law_enters_nominal_prediction=True,local_contact_output=True,
        G4_pass=False,formal_G4_cache_accepted=False)
    engine.pop("content_sha256")
    engine["content_sha256"] = canonical_hash(engine)
    return engine


def predict_contact(cache, x, iq, load):
    result = predict(cache,x,iq,load)
    p = cache["nominal_input"]
    result["branch_torque_Nm"] = contact_torques(result["state20"], np.asarray(p["k"]), np.asarray(p["c"]),
                                              np.asarray(p["N"]), np.asarray(p["contact_half_gap_rad"]))
    return result
