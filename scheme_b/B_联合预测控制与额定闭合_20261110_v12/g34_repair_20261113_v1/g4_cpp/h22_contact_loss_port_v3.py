"""Build and verify contact_port_v3 DLL using additive g4_signed_loss_kernel_v3.h.

Preserves contact_port_v1, contact_port_v2, and g4_signed_loss_kernel_v1/v2.h 100% untouched.
Compiles contact_port_v3/g4_h22_contact_cycle_v3.dll with exact same C ABI,
same contact dead-zone law, same QPC cycle timer, and runs software-only verification:
1) Exact node reproduction on 17-level Iq (816-node) 4D grid (< 1e-11 W).
2) Bit-level equivalence between C++ local-stencil PCHIP (T & Iq) and full-array
   Python PCHIP reference across 1,000 random 4D interior points (< 1e-12 rel diff).
3) Zero-speed continuity & equal one-sided drag derivatives at w=0.
4) Contact-port torque & power-energy balance across 18 flank/dead-zone scenarios.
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
from g4_signed_cycle_run_v1 import SignedCycleBackend
from g4_signed_loss_backend_v1 import NativeSignedLoss, NativeSignedLossPlant, SignedLossSpec
from g4_signed_loss_regression_v1 import fixture, plant, synthetic
from h22_contact_loss_port_v1 import binding, independent_torque, source, swap
from h22_fullsuite_new_location_v1 import LAYOUT, NEW, PLAN


CP_PARENT = EVIDENCE / "g4_signed_cycle_build_20261118a_compile_receipt.json"
OUT = NEW / "S_release" / "contact_port_v3"
KERNEL_V3 = HERE / "g4_signed_loss_kernel_v3.h"
PROOF = OUT / "contact_software_only_proof_v3.json"
LAW_V3 = "signed_logpchip_speed_onesided_iq_pchip_T_linear_Id_v3"


def _py_pchip_slopes(x, y):
    m = len(x)
    if m == 1:
        return [0.0]
    if m == 2:
        d0 = (y[1] - y[0]) / (x[1] - x[0])
        return [d0, d0]
    h = [x[i + 1] - x[i] for i in range(m - 1)]
    d = [(y[i + 1] - y[i]) / h[i] for i in range(m - 1)]
    sl = [0.0] * m
    for i in range(1, m - 1):
        if d[i - 1] * d[i] > 0.0:
            w1 = 2.0 * h[i] + h[i - 1]
            w2 = h[i] + 2.0 * h[i - 1]
            sl[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    def end_sl(h0, h1, d0, d1):
        s = ((2.0 * h0 + h1) * d0 - h0 * d1) / (h0 + h1)
        if s * d0 <= 0.0:
            return 0.0
        if d0 * d1 <= 0.0 and abs(s) > abs(3.0 * d0):
            return 3.0 * d0
        return s
    sl[0] = end_sl(h[0], h[1], d[0], d[1])
    sl[-1] = end_sl(h[-1], h[-2], d[-1], d[-2])
    return sl


def _py_pchip_eval(x, y, q):
    if len(x) == 1:
        return y[0]
    if len(x) == 2:
        t = (q - x[0]) / (x[1] - x[0])
        return (1.0 - t) * y[0] + t * y[1]
    sl = _py_pchip_slopes(x, y)
    i = 0
    while i < len(x) - 2 and q >= x[i + 1]:
        i += 1
    h = x[i + 1] - x[i]
    t = (q - x[i]) / h
    t2, t3 = t * t, t * t * t
    val = (2 * t3 - 3 * t2 + 1) * y[i] + (t3 - 2 * t2 + t) * h * sl[i] + (-2 * t3 + 3 * t2) * y[i + 1] + (t3 - t2) * h * sl[i + 1]
    lo, hi = min(y[i], y[i + 1]), max(y[i], y[i + 1])
    return max(lo, min(hi, val))


def _py_full_eval_v3(Ts, Ids, Iqs, ws, vals, T, Id, Iq, w):
    """Full-array (non-stenciled) reference implementation of kernel v3 for |w| >= w0."""
    pos = w > 0.0
    nc = sum(1 for v in ws if v < 0.0)
    r_idx = list(range(nc, len(ws))) if pos else list(range(nc - 1, -1, -1))
    lw_ax = [math.log(abs(ws[i])) for i in r_idx]
    lw_q = math.log(abs(w))
    f_id = (Id - Ids[0]) / (Ids[1] - Ids[0])
    iq0 = Iqs.index(0.0)
    q_idx = list(range(iq0, len(Iqs))) if Iq >= 0.0 else list(range(0, iq0 + 1))
    xq = [Iqs[i] for i in q_idx]
    out = []
    for c in range(3):
        yq = []
        for iq in q_idx:
            yt = []
            for it in range(len(Ts)):
                v0 = math.exp(_py_pchip_eval(lw_ax, [math.log(vals[it, 0, iq, ri, c]) for ri in r_idx], lw_q))
                v1 = math.exp(_py_pchip_eval(lw_ax, [math.log(vals[it, 1, iq, ri, c]) for ri in r_idx], lw_q))
                yt.append((1.0 - f_id) * v0 + f_id * v1)
            yq.append(_py_pchip_eval(list(Ts), yt, T))
        out.append(max(0.0, _py_pchip_eval(xq, yq, Iq)))
    return np.array(out)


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
            code = swap(code, '#include "g4_signed_loss_kernel_v1.h"', '#include "g4_signed_loss_kernel_v3.h"')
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

    kdst = OUT / "g4_signed_loss_kernel_v3.h"
    with kdst.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(KERNEL_V3.read_text(encoding="utf-8"))
    saved.append(dict(old=source(KERNEL_V3), new=source(kdst)))

    compiler = Path(x["command"][0])
    assert compiler.is_file()
    dll = OUT / "g4_h22_contact_cycle_v3.dll"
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
        status="H22_SIGNED_CONTACT_PORT_V3_COMPILE",
        loss_kernel_law=LAW_V3,
        compile_args=args,
        actual_exit_code=res.returncode,
        elapsed_s=time.monotonic() - start,
        dll=source(dll) if dll.exists() else None,
        compiler=source(compiler),
        log=source(log),
        original_cycle_receipt=source(CP_PARENT),
        original_signed_receipt=source(src),
        kernel_v3_source=source(KERNEL_V3),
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

    # 1. Exact node reproduction, full-array PCHIP stencil equivalence, passivity & zero-speed symmetry on 816-node grid
    Ts = (20.0, 60.0, 100.0, 120.0)
    Ids = (-2.0, 2.0)
    Iqs = (-82.0, -72.0, -61.0, -51.0, -41.0, -30.0, -20.0, -10.0, 0.0, 10.0, 20.0, 30.0, 41.0, 51.0, 61.0, 72.0, 82.0)
    rpms = (-500.0, -200.0, -50.0, 50.0, 200.0, 500.0)
    ws = tuple(r * math.pi / 30.0 for r in rpms)
    vals = np.zeros((len(Ts), len(Ids), len(Iqs), len(ws), 3))
    for iT, T in enumerate(Ts):
        for iD, Id in enumerate(Ids):
            for iQ, Iq in enumerate(Iqs):
                for iW, r in enumerate(rpms):
                    w_abs = abs(r)
                    t_fac = math.exp(-0.015 * (T - 20.0))
                    pm = (0.04 + 0.012 * abs(Iq) + 9e-5 * Iq * Iq + 0.01 * (1.0 if Iq >= 0 else -1.0) * 0.2) * t_fac * ((w_abs / 200.0) ** 2 / (1.0 + (w_abs / 200.0) ** 2))
                    st = (15.0 + 0.25 * abs(Iq) - 0.0008 * Iq * Iq) * (1.0 - 0.001 * (T - 20.0)) * (w_abs / 200.0) ** 1.08
                    ro = (0.20 + 0.00006 * Iq * Iq) * (1.0 - 0.001 * (T - 20.0)) * (w_abs / 200.0) ** 1.50
                    vals[iT, iD, iQ, iW] = [max(pm, 1e-4), st, ro]
    spec = SignedLossSpec(Ts, Ids, Iqs, ws, vals, 2.5, dict(scope="v3_unit_test"))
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

        # Zero-speed continuity & equal one-sided drag derivatives at w=0 (at both T=40 and T=80)
        drag_slope_diff = 0.0
        for T_test in (40.0, 80.0, 100.0):
            z0 = nsl.evaluate(T_test, 0.0, 35.0, 0.0)
            assert np.all(z0 == 0.0)
            eps = 1e-4
            zp = nsl.evaluate(T_test, 0.0, 35.0, eps)
            zm = nsl.evaluate(T_test, 0.0, 35.0, -eps)
            drag_slope_diff = max(drag_slope_diff, abs((zp[3] / eps) - (zm[3] / (-eps))))
        assert drag_slope_diff < 1e-7, drag_slope_diff

        # Random 1000-point interior passivity + exact equivalence with full-array Python PCHIP reference
        rng = np.random.default_rng(20261222)
        max_stencil_rel_diff = 0.0
        w0 = 50.0 * math.pi / 30.0
        for _ in range(1000):
            T = float(rng.uniform(20.0, 120.0))
            Id = float(rng.uniform(-2.0, 2.0))
            Iq = float(rng.uniform(-82.0, 82.0))
            w = float(rng.uniform(-500.0 * math.pi / 30.0, 500.0 * math.pi / 30.0))
            got = nsl.evaluate(T, Id, Iq, w)
            assert np.all(np.isfinite(got)) and np.all(got[:3] >= 0.0)
            if w != 0.0:
                assert got[3] * w >= 0.0
            if abs(w) >= w0:
                ref = _py_full_eval_v3(Ts, Ids, Iqs, ws, vals, T, Id, Iq, w)
                rel = float(np.max(np.abs(got[:3] - ref) / np.maximum(np.abs(ref), 1e-12)))
                max_stencil_rel_diff = max(max_stencil_rel_diff, rel)
        assert max_stencil_rel_diff < 1e-12, max_stencil_rel_diff
    finally:
        nsl.close()

    # 2. Contact-port torque & power-energy balance check (identical to v1 & v2!)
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
        schema="H22_SIGNED_CONTACT_NATIVE_ABI_TEST_V3",
        utc=utc(),
        compiled=source(receipt),
        dll=source(dll),
        loss_kernel_law=LAW_V3,
        max_grid_node_reproduction_error_W=max_node_err,
        max_local_stencil_vs_full_pchip_rel_diff=max_stencil_rel_diff,
        zero_speed_one_sided_drag_slope_diff=drag_slope_diff,
        random_1000_interior_passivity_pass=True,
        case_scenarios=scenarios,
        max_power_energy_difference_W=max(s["power_check_difference_W"] for s in scenarios),
        all_software_checks_pass=True,
        G4_pass=False,
    ))
    guard()
    print(
        f"H22_CONTACT_PORT_V3_VERIFIED node_err={max_node_err:.2e} stencil_diff={max_stencil_rel_diff:.2e} "
        f"drag_diff={drag_slope_diff:.2e} max_pwr_diff={max(s['power_check_difference_W'] for s in scenarios):.2e} {PROOF}",
        flush=True,
    )


if __name__ == "__main__":
    dll, receipt = link_build()
    check_port(dll, receipt)
