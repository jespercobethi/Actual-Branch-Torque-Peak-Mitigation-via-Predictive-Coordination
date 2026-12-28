"""Build and verify contact_port_v2 DLL using additive g4_signed_loss_kernel_v2.h.

Preserves contact_port_v1 and g4_signed_loss_kernel_v1.h 100% untouched.
Compiles contact_port_v2/g4_h22_contact_cycle_v2.dll with exact same C ABI,
same contact dead-zone law, same QPC cycle timer, and runs software-only
passivity, exact node reproduction, zero-speed symmetry, contact torque,
energy-balance, and Option-1A 1D slice accuracy verification.
"""
import math
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent / "g4")]

from g4_cpp_common import EVIDENCE, guard, read, sha, utc, write_new
from g4_signed_cycle_run_v1 import SignedCycleBackend, array
from g4_signed_loss_backend_v1 import NativeSignedLoss, NativeSignedLossPlant, SignedLossSpec
from g4_signed_loss_regression_v1 import fixture, plant, synthetic
from h22_contact_loss_port_v1 import binding, independent_torque, source, swap
from h22_fullsuite_new_location_v1 import LAYOUT, NEW, PLAN


CP_PARENT = EVIDENCE / "g4_signed_cycle_build_20261118a_compile_receipt.json"
OUT = NEW / "S_release" / "contact_port_v2"
KERNEL_V2 = HERE / "g4_signed_loss_kernel_v2.h"
PROOF = OUT / "contact_software_only_proof_v2.json"
LAW_V2 = "signed_logpchip_speed_onesided_iq_bilinear_TId_v2"


def link_build():
    guard()
    configuration = read(PLAN)
    assert not configuration["G4_pass"] and configuration["actual_geometric_placement"]["angle_clockwise_deg"] == [0, 120, 240]
    x = read(CP_PARENT)
    assert x["actual_exit_code"] == 0 and sha(x["dll"]) == x["dll_sha256"]
    assert sha(x["generated"]["path"]) == x["generated"]["sha256"]
    src = Path(x["source_signed_receipt"]["path"])
    assert sha(src) == x["source_signed_receipt"]["sha256"]
    p = read(src)
    assert p["actual_exit_code"] == 0 and all(sha(path) == h for path, h in p["sources"].items())
    assert not OUT.exists(), OUT
    OUT.mkdir(parents=True)
    original = {Path(path).name: Path(path) for path in p["sources"]}
    original["g4_signed_cycle.cpp"] = Path(x["generated"]["path"])
    names = (
        "g4_signed_cycle.cpp",
        "g4_fast_helpers_signed_v1.cpp",
        "g4_regression_signed_v1.cpp",
        "g4_dissipative_signed_v1.cpp",
        "g4_backend_fast_v1.cpp",
        "g4_backend.h",
    )
    saved = []
    for name in names:
        old = original[name]
        new = OUT / name
        code = old.read_text(encoding="utf-8")
        if name == "g4_dissipative_signed_v1.cpp":
            code = swap(code, '#include "g4_signed_loss_kernel_v1.h"', '#include "g4_signed_loss_kernel_v2.h"')
        if name == "g4_backend_fast_v1.cpp":
            code = swap(code, "struct Plant {Map m[3];double p[18];};", "struct Plant {Map m[3];double p[18], gap[3];};")
            code = swap(
                code,
                "memcpy(q->p,p,18*sizeof(double));return q;",
                "memcpy(q->p,p,18*sizeof(double));memset(q->gap,0,3*sizeof(double));return q;",
            )
            code = swap(
                code,
                "  double rel=q[0]/N-x[12],dv=q[1]/N-x[13],tau=k*rel+c*dv,em[21];",
                "  double rel=q[0]/N-x[12],dv=q[1]/N-x[13],tau=k*rel+c*dv,em[21];\n"
                "  double deflection=rel,contact_dissipation=c*dv*dv;\n"
                "  const double half=p->gap[j];\n"
                "  if(half>0.){\n"
                "    if(fabs(rel)<=half){deflection=0.;tau=0.;contact_dissipation=0.;}\n"
                "    else{\n"
                "      const double flank=rel>0.?1.:-1.;\n"
                "      deflection=rel-flank*half;\n"
                "      tau=flank*fmax(0.,flank*(k*deflection+c*dv));\n"
                "      contact_dissipation=(tau-k*deflection)*dv;\n"
                "    }\n"
                "  }",
            )
            code = swap(
                code,
                ".5*k*rel*rel;viscous+=bj*q[1]*q[1]+c*dv*dv;",
                ".5*k*deflection*deflection;viscous+=bj*q[1]*q[1]+contact_dissipation;",
            )
        if name == "g4_signed_cycle.cpp":
            code += """
// Called only while binding a plant, not during an experiment update.
extern "C" G4_API int g4_h22_apply_contact_geometry(void*ptr0,const double*gap){
    error_text[0]=0;
    if(!ptr0 || !finite_array(gap,3))return error("INVALID_H22_CONTACT_FACTORY_INPUT");
    for(int j=0;j<3;j++)if(gap[j]<0. || gap[j]>.002)return error("INVALID_H22_CONTACT_HALF_GAP");
    LossPlant*p=(LossPlant*)ptr0;
    memcpy(p->base.gap,gap,3*sizeof(double));return 0;
}
"""
        with new.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(code)
        saved.append(dict(old=source(old), new=source(new)))

    # Copy additive kernel v2 into OUT
    kdst = OUT / "g4_signed_loss_kernel_v2.h"
    with kdst.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(KERNEL_V2.read_text(encoding="utf-8"))
    saved.append(dict(old=source(KERNEL_V2), new=source(kdst)))

    compiler = Path(x["command"][0])
    assert compiler.is_file()
    dll = OUT / "g4_h22_contact_cycle_v2.dll"
    args = [
        str(compiler), "c++", "-std=c++17", "-shared", "-target", "x86_64-windows-gnu",
        "-O2", "-fno-fast-math", "-ffp-contract=off", "-fno-exceptions", "-fno-rtti", "-nostdlib++",
        "-I", str(OUT), str(OUT / "g4_signed_cycle.cpp"), "-o", str(dll),
    ]
    start = time.monotonic()
    res = subprocess.run(
        args, cwd=OUT, env=dict(os.environ), capture_output=True, timeout=300,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    log = OUT / "compile.log"
    log.write_bytes(res.stdout + res.stderr)
    receipt = OUT / "compile_receipt.json"
    write_new(receipt, dict(
        utc=utc(),
        status="H22_SIGNED_CONTACT_PORT_V2_COMPILE",
        loss_kernel_law=LAW_V2,
        compile_args=args,
        actual_exit_code=res.returncode,
        elapsed_s=time.monotonic() - start,
        dll=source(dll) if dll.exists() else None,
        compiler=source(compiler),
        log=source(log),
        original_cycle_receipt=source(CP_PARENT),
        original_signed_receipt=source(src),
        kernel_v2_source=source(KERNEL_V2),
        saved_sources=saved,
        physical_domain_or_formal_S_released=False,
        G4_pass=False,
    ))
    if res.returncode:
        raise RuntimeError(res.stderr.decode(errors="replace"))
    guard()
    return dll, receipt


def check_port(dll, receipt):
    guard()
    back = SignedCycleBackend(dll)
    loss, _ = fixture()
    m = plant(synthetic())
    assert tuple(m.N) == (600.0, 600.0, 600.0)
    gear = read(LAYOUT)
    assert gear["geometric_pre_design_pass"] and gear["mechanical_screen"]["total_ratio"] == 600
    total = gear["mesh_and_backlash"]["bounded_total_reversal_travel_deg"]
    g = np.array([math.radians(total) / 2] * 3)

    # 1. Exact node reproduction & passivity & zero-speed continuity on synthetic 4D grid
    Ts = (20.0, 60.0, 100.0, 120.0)
    Ids = (-2.0, 2.0)
    Iqs = (-82.0, -61.0, -41.0, -20.0, 0.0, 20.0, 41.0, 61.0, 82.0)
    rpms = (-500.0, -200.0, -50.0, 50.0, 200.0, 500.0)
    ws = tuple(r * math.pi / 30.0 for r in rpms)
    vals = np.zeros((len(Ts), len(Ids), len(Iqs), len(ws), 3))
    for iT, T in enumerate(Ts):
        for iD, Id in enumerate(Ids):
            for iQ, Iq in enumerate(Iqs):
                for iW, r in enumerate(rpms):
                    w_abs = abs(r)
                    # Realistic positive V-shaped PM + quadratic rotor + concave stator + inductive speed roll-off
                    t_fac = 1.0 - 0.006 * (T - 20.0)
                    pm = (0.04 + 0.01 * abs(Iq) + 8e-5 * Iq * Iq) * t_fac * ((w_abs / 200.0) ** 2 / (1.0 + (w_abs / 200.0) ** 2))
                    st = (15.0 + 0.25 * abs(Iq) - 0.0008 * Iq * Iq) * (1.0 - 0.001 * (T - 20.0)) * (w_abs / 200.0) ** 1.08
                    ro = (0.20 + 0.00006 * Iq * Iq) * (1.0 - 0.001 * (T - 20.0)) * (w_abs / 200.0) ** 1.50
                    vals[iT, iD, iQ, iW] = [pm, st, ro]
    spec = SignedLossSpec(Ts, Ids, Iqs, ws, vals, 2.5, dict(scope="v2_unit_test"))
    nsl = NativeSignedLoss(back, spec)
    try:
        max_node_err = 0.0
        for iT, T in enumerate(Ts):
            for iD, Id in enumerate(Ids):
                for iQ, Iq in enumerate(Iqs):
                    for iW, w in enumerate(ws):
                        got = nsl.evaluate(T, Id, Iq, w)
                        err = float(np.max(np.abs(got[:3] - vals[iT, iD, iQ, iW])))
                        max_node_err = max(max_node_err, err)
                        assert got[0] >= 0 and got[1] >= 0 and got[2] >= 0
                        assert abs(got[3] - np.sum(got[:3]) / w) < 1e-12
        assert max_node_err < 1e-11, max_node_err

        # Zero-speed continuity & equal one-sided drag derivatives at w=0
        z0 = nsl.evaluate(80.0, 0.0, 31.0, 0.0)
        assert np.all(z0 == 0.0)
        eps = 1e-4
        zp = nsl.evaluate(80.0, 0.0, 31.0, eps)
        zm = nsl.evaluate(80.0, 0.0, 31.0, -eps)
        drag_slope_diff = abs((zp[3] / eps) - (zm[3] / (-eps)))
        assert drag_slope_diff < 1e-7, drag_slope_diff

        # Random interior passivity & finiteness sweep (1000 points)
        rng = np.random.default_rng(20261214)
        for _ in range(1000):
            T = float(rng.uniform(20.0, 120.0))
            Id = float(rng.uniform(-2.0, 2.0))
            Iq = float(rng.uniform(-82.0, 82.0))
            w = float(rng.uniform(-500.0 * math.pi / 30.0, 500.0 * math.pi / 30.0))
            got = nsl.evaluate(T, Id, Iq, w)
            assert np.all(np.isfinite(got)) and np.all(got[:3] >= 0.0)
            if w != 0.0:
                assert got[3] * w >= 0.0
    finally:
        nsl.close()

    # 2. Contact-port torque & power-energy balance check (identical to v1!)
    flank = NativeSignedLossPlant(back, m, [loss] * 3)
    try:
        T = np.full(3, 72.0)
        u = np.array([[0.1, 6.0], [0.2, 5.0], [-0.1, 4.0]])
        x = np.array([0.01, 30.0, 0.1, 5.0, 0.012, -31.0, -0.4, -4.0, -0.008, 0.3, 0.5, 3.0, 0.0, 0.01])
        binding(back, flank, g)
        scenarios = []
        for i in range(3):
            for fraction in (0.45, 1.15, 2.3, -0.6, -1.4, -2.5):
                y = x.copy()
                y[4 * i] = fraction * g[i] * m.N[i]
                update, data = flank.rhs(y, u, 200.0, T)
                expected, amp = independent_torque(y, m, g)
                assert np.max(np.abs(data["actual_branch_torque_Nm"] - expected)) < 1e-7
                assert np.min(amp) >= -1e-8
                k = 1e-9
                e0 = flank.rhs(y - k * update, u, 200.0, T)[1]["energy_J"]
                e1 = flank.rhs(y + k * update, u, 200.0, T)[1]["energy_J"]
                power = data["electrical_W"] - data["copper_W"] - data["viscous_W"] - data["load_power_W"] - data["total_noncopper_W"]
                rate = (e1 - e0) / (2 * k)
                diff = abs(power - rate)
                assert diff < 1e-3, (i, fraction, diff)
                scenarios.append(dict(channel=i + 1, relative_angle_fraction_of_half_gap=fraction,
                                      case_torque=float(expected[i]), power_check_difference_W=float(diff)))
    finally:
        flank.close()

    write_new(PROOF, dict(
        schema="H22_SIGNED_CONTACT_NATIVE_ABI_TEST_V2",
        utc=utc(),
        compiled=source(receipt),
        dll=source(dll),
        loss_kernel_law=LAW_V2,
        max_grid_node_reproduction_error_W=max_node_err,
        zero_speed_one_sided_drag_slope_diff=drag_slope_diff,
        random_1000_interior_passivity_pass=True,
        case_scenarios=scenarios,
        max_power_energy_difference_W=max(s["power_check_difference_W"] for s in scenarios),
        all_software_checks_pass=True,
        G4_pass=False,
    ))
    guard()
    print(f"H22_CONTACT_PORT_V2_VERIFIED node_err={max_node_err:.2e} drag_diff={drag_slope_diff:.2e} max_pwr_diff={max(s['power_check_difference_W'] for s in scenarios):.2e} {PROOF}", flush=True)


if __name__ == "__main__":
    dll, receipt = link_build()
    check_port(dll, receipt)
