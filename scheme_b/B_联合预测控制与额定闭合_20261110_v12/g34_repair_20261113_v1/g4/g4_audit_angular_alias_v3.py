"""Measure the best possible angular torque error on previously observed q80 geometry data."""
import argparse
import os
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from scipy.optimize import linprog

from g4_native_evidence_v3 import WORK, source, write_new
from g4_native_queue_runner_v3 import check_sources
from g34_common import guard, read, utc


COUNT = 24


def source_ring(manifest, tilt):
    rows = sorted((row for row in manifest["independently_reused_rows"]
                   if row["tilt_deg"] == tilt and row["temperature_C"] == 20 and row["id_A"] == 0
                   and row["iq_A"] == 80 and row["mesh_level"] == 1), key=lambda row: row["angle_deg"])
    assert len(rows) == COUNT and np.max(np.abs(np.asarray([row["angle_deg"] for row in rows]) -
                                             np.arange(COUNT) * 20 / COUNT)) < 1e-10
    check_sources(row["raw_waveform"] for row in rows)
    return rows


def angular_dict(phase, orders):
    columns = [np.ones_like(phase)] if 0 in orders else []
    for order in orders:
        if not order:
            continue
        columns.append(np.cos(order * phase))
        if order != COUNT // 2:
            columns.append(np.sin(order * phase))
    return np.column_stack(columns)


def minimax_ring(y, maximum_angular_order):
    phase = np.arange(COUNT) * 2 * np.pi / COUNT
    retained = angular_dict(phase, range(maximum_angular_order + 1))
    omitted = angular_dict(phase, range(maximum_angular_order + 1, COUNT // 2 + 1))
    assert np.max(np.abs(retained.T @ omitted)) < 1e-12
    zero = np.zeros(retained.shape[1])
    upper = np.column_stack([retained, -np.ones(COUNT)])
    lower = np.column_stack([-retained, -np.ones(COUNT)])
    solution = linprog(np.append(zero, 1), A_ub=np.vstack([upper, lower]), b_ub=np.concatenate([y, -y]),
                       bounds=[(None, None)] * len(zero) + [(0, None)], method="highs")
    assert solution.success
    marginal = solution.ineqlin.marginals
    weight = marginal[:COUNT] - marginal[COUNT:]
    high_coeff, _, _, _ = np.linalg.lstsq(omitted, weight, rcond=None)
    high_only = omitted @ high_coeff
    assert np.max(np.abs(retained.T @ high_only)) < 1e-12
    magnitude = abs(high_only @ y) / np.abs(high_only).sum()
    assert abs(magnitude - solution.fun) <= 1e-8
    assert np.max(np.abs(retained @ solution.x[:-1] - y)) <= solution.fun + 1e-8
    projection_residual = y - retained @ np.linalg.lstsq(retained, y, rcond=None)[0]
    spectrum = np.fft.rfft(y) / COUNT
    amplitudes = {str(index * 6): float(abs(value) * (1 if index in (0, 12) else 2))
                  for index, value in enumerate(spectrum)}
    guard_Nm = 2e-8
    return dict(largest_retained_electrical_harmonic=6 * maximum_angular_order,
                retained_resolution_columns=retained.shape[1], minimum_possible_RMS_Nm=float(np.linalg.norm(projection_residual) / np.sqrt(COUNT)),
                minimax_LP_primal_error_Nm=float(solution.fun),
                conservative_high_only_dual_lower_bound_Nm=float(magnitude - guard_Nm),
                raw_dual_Nm=float(magnitude), numerical_margin_Nm=guard_Nm,
                exact_orthogonality_definition="Use stored coefficients of omitted integer cos/sin modes on exact roots of unity.",
                omitted_basis_dual_coefficients=high_coeff.tolist(), omitted_electrical_harmonic_orders=list(
                    range(6 * (maximum_angular_order + 1), 73, 6)),
                dual_leakage_computed_max=float(np.max(np.abs(retained.T @ high_only))),
                reference_peak_Nm_needed_to_make_two_percent_possible=float((magnitude - guard_Nm) / 0.02),
                resolved_discrete_torque_amplitude_Nm=amplitudes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    guard()
    assert args.output.resolve().is_relative_to(WORK.resolve())
    manifest = read(args.manifest)
    check_sources(manifest["source_manifest"] + manifest["independently_reused_sources"])
    models = []
    for tilt in manifest["motors"]:
        rows = source_ring(manifest, tilt)
        y = np.asarray([row["Te_Nm"] for row in rows])
        observed_peak = float(max(abs(y)))
        models.append(dict(tilt_deg=tilt, temperature_C=20, id_A=0, iq_A=80, previously_observed_ring_peak_Nm=observed_peak,
                           ring_native_rows=rows, cutoffs=[minimax_ring(y, order) for order in (2, 3, 4, 5, 6, 8, 10)]))
    output = dict(schema="B_G4_PREVIOUS_GEOMETRY_RING_MINIMAX_ANGLE_AUDIT_V3", utc=utc(), auditor=source(Path(__file__)),
                  manifest=source(args.manifest), motor_results=models, full_training_normalization_peak_known=False,
                  electrical_nyquist_harmonic=72, near_zero_error_gate_or_resources_changed=False,
                  scope="All 24 q80 cold angles were available during original geometry selection. The diagnostic is not an independent fit validation. "
                        "Lower bound is necessary when both the training and interleaved evaluated angles must pass. "
                        "Normalization used prospectively is the still-unknown per-motor native training peak, reported as a required minimum.",
                  formal_G4_release=False)
    write_new(args.output, output)
    print("ANGULAR_MINIMAX " + " | ".join(f"V{row['tilt_deg']} h30 lower={row['cutoffs'][3]['conservative_high_only_dual_lower_bound_Nm']:.6f}Nm"
                                            for row in models), flush=True)
    guard()
