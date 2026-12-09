"""Bound differential energy and the nominal torque inverse over a complete cell cover."""
import argparse
from collections import defaultdict
import itertools
import math
import os
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

from g4_native_evidence_v3 import WORK, source, write_new
from g34_common import guard, read, utc


PERIOD = math.pi / 3


def derivative(coefficients, scale, order_d=0, order_q=0, order_theta=0):
    accum = defaultdict(float)
    for (degree_d, degree_q, harmonic, trig), coefficient in coefficients.items():
        if degree_d < order_d or degree_q < order_q or harmonic == 0 and order_theta:
            continue
        weight_d = math.prod(range(degree_d - order_d + 1, degree_d + 1)) / scale[0] ** order_d
        weight_q = math.prod(range(degree_q - order_q + 1, degree_q + 1)) / scale[1] ** order_q
        weight_a = 1
        for _ in range(order_theta):
            weight_a *= -harmonic if trig == "cos" else harmonic
            trig = "sin" if trig == "cos" else "cos"
        accum[(degree_d - order_d, degree_q - order_q, harmonic, trig)] += coefficient * weight_d * weight_q * weight_a
    return dict(accum)


def multiply_current_q(coefficients, scale_q):
    return {(degree_d, degree_q + 1, harmonic, trig): weight * scale_q
            for (degree_d, degree_q, harmonic, trig), weight in coefficients.items()}


def combine(*parts):
    accum = defaultdict(float)
    for part in parts:
        for term, coefficient in part.items():
            accum[term] += coefficient
    return dict(accum)


def restrict_id_zero(poly):
    return {key: coefficient for key, coefficient in poly.items() if key[0] == 0}


def monomial_bound(low, high, degree):
    if degree == 0:
        return np.ones_like(low), np.ones_like(high)
    points = low ** degree, high ** degree
    if degree % 2:
        return points
    return np.where((low <= 0) & (high >= 0), 0.0, np.minimum(*points)), np.maximum(*points)


def product_interval(first, second):
    alternatives = tuple(left * right for left, right in itertools.product(first, second))
    return np.minimum.reduce(alternatives), np.maximum.reduce(alternatives)


def cell_bounds(cells, *polynomials):
    def mod_power(axis, degree):
        key = (axis, degree)
        if key not in powers:
            powers[key] = monomial_bound(cells[:, 2 * axis], cells[:, 2 * axis + 1], degree)
        return powers[key]

    def angular(harmonic, trig):
        key = harmonic, trig
        if key not in angles:
            center = 0.5 * (cells[:, 4] + cells[:, 5])
            radius = 0.5 * harmonic * (cells[:, 5] - cells[:, 4])
            center_value = (np.cos if trig == "cos" else np.sin)(harmonic * center)
            angles[key] = (np.maximum(-1.0, center_value - radius), np.minimum(1.0, center_value + radius))
        return angles[key]

    powers, angles = {}, {}
    output = []
    for coefficients in polynomials:
        lower = np.zeros(len(cells))
        upper = np.zeros(len(cells))
        for (degree_d, degree_q, harmonic, trig), coefficient in coefficients.items():
            if coefficient == 0:
                continue
            low, high = product_interval(product_interval(mod_power(0, degree_d), mod_power(1, degree_q)), angular(harmonic, trig))
            if coefficient > 0:
                lower += coefficient * low
                upper += coefficient * high
            else:
                lower += coefficient * high
                upper += coefficient * low
        pad = 1e-12 * (1 + sum(abs(coefficient) for coefficient in coefficients.values()))
        output.append((lower - pad, upper + pad))
    return output


def evaluate_cell_lower_bounds(cells, polynomials, torque_factor):
    dd, qq, dq, derivative_q = cell_bounds(cells, *polynomials)
    offdiagonal = np.maximum(np.abs(dq[0]), np.abs(dq[1]))
    eig = 0.5 * (dd[0] + qq[0] - np.hypot(dd[0] - qq[0], 2 * offdiagonal)) - 1e-12
    return eig, torque_factor * derivative_q[0]


def screen_temperature(terms, coefficients, scale, torque_factor, minimum_H):
    full = dict(zip(terms, coefficients, strict=True))
    dd = derivative(full, scale, order_d=2)
    qq = derivative(full, scale, order_q=2)
    dq = derivative(full, scale, order_d=1, order_q=1)
    fd = derivative(full, scale, order_d=1)
    ftheta = derivative(full, scale, order_theta=1)
    fqtheta = derivative(full, scale, order_q=1, order_theta=1)
    inverse_derivative = restrict_id_zero(combine(fd, multiply_current_q(dq, scale[1]), fqtheta))
    inverse_torque = restrict_id_zero(combine(multiply_current_q(fd, scale[1]), ftheta))
    polynomials = (dd, qq, dq, inverse_derivative)
    axis_edges = [np.linspace(-1, 1, 5), np.linspace(-1, 1, 17), np.linspace(0, PERIOD, 49)]
    pairs = [list(zip(axis[:-1], axis[1:])) for axis in axis_edges]
    cells = np.asarray([tuple(itertools.chain.from_iterable(cell)) for cell in itertools.product(*pairs)])
    lower_H = None
    lower_slope = None
    accepted = 0
    checked = 0
    counterexample = None
    for depth in range(10):
        if not len(cells):
            break
        eigenvalue, slope = evaluate_cell_lower_bounds(cells, polynomials, torque_factor)
        checked += len(cells)
        good = (eigenvalue > minimum_H) & (slope > 0)
        if np.any(good):
            local_H, local_slope = float(min(eigenvalue[good])), float(min(slope[good]))
            lower_H = min(lower_H, local_H) if lower_H is not None else local_H
            lower_slope = min(lower_slope, local_slope) if lower_slope is not None else local_slope
            accepted += int(np.count_nonzero(good))
        cells = cells[~good]
        if not len(cells):
            break
        centers = np.repeat(0.5 * (cells[:, ::2] + cells[:, 1::2]), 2, axis=1)
        center_H, center_slope = evaluate_cell_lower_bounds(centers, polynomials, torque_factor)
        invalid = (center_H < minimum_H - 1e-9) | (center_slope < -1e-7)
        if np.any(invalid):
            failing_index = int(np.flatnonzero(invalid)[0])
            center = centers[failing_index, ::2]
            counterexample = dict(Id_A=float(center[0] * scale[0]), Iq_A=float(center[1] * scale[1]),
                                  theta_e_rad=float(center[2]), minimum_H_H=float(center_H[failing_index]),
                                  nominal_Id0_Te_derivative_Nm_per_A=float(center_slope[failing_index]))
            break
        if len(cells) > 30000 or depth == 9:
            break
        widths = (cells[:, 1::2] - cells[:, ::2]) * np.array([0.5, 0.5, 1 / PERIOD])
        axis = np.argmax(widths, axis=1)
        index = np.arange(len(cells))
        halfway = 0.5 * (cells[index, 2 * axis] + cells[index, 2 * axis + 1])
        first = cells.copy()
        second = cells.copy()
        first[index, 2 * axis + 1] = halfway
        second[index, 2 * axis] = halfway
        cells = np.concatenate([first, second])
    angle = np.linspace(0, PERIOD, 601)
    torque_bounds = {}
    for current in (-40, 40):
        capacity_cells = np.column_stack([np.zeros(len(angle) - 1)] * 2 + [
            np.full(len(angle) - 1, current / scale[1])] * 2 + [angle[:-1], angle[1:]])
        (torque_lo, torque_hi), = cell_bounds(capacity_cells, inverse_torque)
        torque_bounds[str(current)] = dict(lower_Nm=float(torque_factor * min(torque_lo)),
                                           upper_Nm=float(torque_factor * max(torque_hi)))
    capability = torque_bounds["-40"]["upper_Nm"] < 0 < torque_bounds["40"]["lower_Nm"]
    return dict(complete_cover_positive=bool(len(cells) == 0), inverse_sign_check_at_minimum_received40A=capability,
                passed=bool(len(cells) == 0 and capability), checked_cell_count=checked,
                accepted_leaf_count=accepted, unresolved_cell_count=len(cells), counterexample=counterexample,
                minimum_eigenvalue_bound_H=lower_H if not len(cells) else None,
                minimum_Id0_Te_slope_bound_Nm_A=lower_slope if not len(cells) else None,
                nominal_Id0_torque_bounds_Nm_at_minimum_received_current=torque_bounds)


def certify(model):
    domain = model["domain"]
    scale = model["current_scale_A"]
    assert model["current_center_A"] == [0, 0] and model["pole_pairs"] == 3
    assert domain["id_A"] == [-scale[0], scale[0]] and domain["iq_A"] == [-scale[1], scale[1]]
    assert math.hypot(*scale) <= domain["dq_norm_max_A"] and scale[1] >= 80
    terms = [tuple(term) for term in model["terms"]]
    assert len(terms) == len(set(terms)) and len(terms) <= 256
    assert all(degree_d >= 0 and degree_q >= 0 and harmonic >= 0 and harmonic % 6 == 0 and trig in ("cos", "sin")
               for degree_d, degree_q, harmonic, trig in terms)
    coefficient_planes = model["coefficients"]
    temperatures = model["temperatures_C"]
    assert domain["temperature_C"] == [temperatures[0], temperatures[-1]]
    assert np.all(np.diff(temperatures) > 0)
    assert len(temperatures) == len(coefficient_planes) and np.all(np.isfinite(coefficient_planes))
    screened = []
    for temperature, coefficients in zip(temperatures, coefficient_planes, strict=True):
        screened.append(dict(temperature_C=temperature, **screen_temperature(
            terms, coefficients, scale, 1.5 * model["pole_pairs"], domain["minimum_differential_inductance_H"])))
    passed = all(row["passed"] for row in screened)
    return dict(passed=passed, temperature_planes=screened,
                capacity_sign_covers_full_received_40_to_80_A=passed,
                mathematical_domain_checked=domain, electrical_angle_period_rad=PERIOD,
                temperature_extension="H, torque and torque derivative affine in interpolated coefficients; "
                                      "positive-definite matrices and positive derivatives are preserved by convex mixtures",
                numeric_scope="Conservative interval operations and trigonometric Lipschitz bounds in double precision with explicit padding. "
                              "This is a numerical model property, not an electromagnetic fit or hardware claim.",
                formal_G4_release=False)


def self_check():
    base = dict(terms=[[1, 0, 0, "cos"], [2, 0, 0, "cos"], [0, 2, 0, "cos"], [1, 1, 0, "cos"]],
                coefficients=[[0.6, 0.002, 11.767, -0.07708], [0.55, 0.002, 11.767, -0.07708]],
                temperatures_C=[20, 120], current_center_A=[0, 0], current_scale_A=[2, 82],
                domain=dict(id_A=[-2, 2], iq_A=[-82, 82], temperature_C=[20, 120], dq_norm_max_A=83,
                            minimum_differential_inductance_H=1e-6), pole_pairs=3)
    positive = certify(base)
    failed = {}
    weak = {**base, "coefficients": [[0.6, -0.002, 11.767, -0.07708], [0.55, 0.002, 11.767, -0.07708]]}
    failed["negative_H"] = certify(weak)
    reversed_Te = {**base, "coefficients": [[-0.6, 0.002, 11.767, -0.07708], [-0.55, 0.002, 11.767, -0.07708]]}
    failed["negative_nominal_torque_derivative"] = certify(reversed_Te)
    assert positive["passed"] and all(not report["passed"] for report in failed.values())
    return dict(input_class="analytic sign/curvature fixtures only", expected_positive=positive, expected_negative=failed,
                synthetic_check_pass=True, formal_G4_release=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--self-check", action="store_true")
    args = parser.parse_args()
    guard()
    assert args.output.resolve().is_relative_to(WORK.resolve())
    assert args.self_check != bool(args.model)
    result = self_check() if args.self_check else certify(read(args.model))
    write_new(args.output, dict(utc=utc(), source=source(Path(__file__)),
                model_source=source(args.model) if args.model else None, **result))
    print(f"COENERGY_CELL_SCREEN passed={result.get('passed', result.get('synthetic_check_pass'))} {args.output}", flush=True)
    guard()
