"""Independent physical-sample readback and paired decision; never starts a run."""
from __future__ import annotations

import math
import numpy as np


def check(condition, message):
    if not condition:
        raise ValueError(message)


def finite(value, shape, name):
    value = np.asarray(value, dtype=np.float64)
    check(value.shape == shape and np.isfinite(value).all(), f'bad {name}')
    return value


def reconstruct(*, time, state, angle_ref, true_cap, received_cap, voltage, iq_applied,
                gear_ratio, stiffness, diffusion, bus_V, ref_end_s, cap_events_s,
                fallback_steps, excess_limit_Nm=80000., iq_requested=None,
                numerical_failure_steps=0, candidate_numeric_failures=0):
    """Actions at left samples and state metrics through the final sample. No map truth enters the controller."""
    t = np.asarray(time, dtype=np.float64)
    check(t.ndim == 1 and len(t) > 1 and np.isfinite(t).all(), 'bad time axis')
    n = len(t)
    dt = float(t[1] - t[0]); stride = 10
    check(dt > 0 and (n-1) % stride == 0 and
          np.max(np.abs(t - (t[0] + dt*np.arange(n)))) <= 1e-11, 'bad sampled time spacing')
    check(t[0] <= ref_end_s <= t[-1], 'bad reference end')
    x = finite(state, (n, 14), 'state'); ref = finite(angle_ref, (n,), 'reference')
    true_cap = finite(true_cap, (n, 3), 'true current capability')
    received = finite(received_cap, (n, 3), 'received current capability')
    check(np.all(true_cap >= 0) and np.all(received >= 0), 'negative current capability')
    v = finite(voltage, (n-1, 3, 2), 'dq voltage')
    iq_applied = finite(iq_applied, (n-1, 3), 'applied Iq reference')
    N = finite(gear_ratio, (3,), 'gear ratio'); k = finite(stiffness, (3,), 'stiffness')
    c = finite(diffusion, (3,), 'shaft damping')
    check(np.all(N > 0) and np.all(k > 0) and np.all(c >= 0), 'bad drivetrain coefficients')
    check(np.isfinite(bus_V) and bus_V > 0 and np.isfinite(excess_limit_Nm) and excess_limit_Nm > 0,
          'bad voltage/torque limit')
    cap_events = np.asarray(cap_events_s, dtype=float)
    check(cap_events.ndim == 1 and np.isfinite(cap_events).all() and np.all(np.diff(cap_events) > 0), 'bad switch times')
    changed = np.flatnonzero(np.any(true_cap[1:] != true_cap[:-1], axis=1))+1
    # Thresholds refer to registered command times; the exporter may schedule at the first sample after a switch.
    check(len(changed) == len(cap_events) and np.all(abs(t[changed]-cap_events) <= dt+1e-11), 'true cap switches not registered')
    check(isinstance(fallback_steps, (int, np.integer)) and 0 <= fallback_steps <= (n-1)//stride,
          'actor fallback readback is required')
    omega, nu = x[:, [1, 5, 9]], x[:, 13]
    tau = k*(x[:, [0, 4, 8]]/N - x[:, 12, None]) + c*(omega/N - nu[:, None])
    cur = np.hypot(x[:, [2, 6, 10]], x[:, [3, 7, 11]])
    share = tau - (received / np.maximum(received.sum(axis=1, keepdims=True), np.finfo(float).eps))*tau.sum(axis=1, keepdims=True)
    angle = (x[:, 12] - ref)*180/np.pi
    excess = np.maximum(abs(tau[:-1])-excess_limit_Nm, 0.)
    keep = t >= .05
    for edge in cap_events:
        keep &= ~((t >= edge) & (t < edge + .01))
    check(np.any(keep), 'no scored current samples')
    vpk = float(np.max(np.hypot(v[:, :, 0], v[:, :, 1])))
    clip_error = float(np.max(np.maximum(abs(iq_applied)-true_cap[:-1], 0.)))
    check(clip_error < 1e-8, 'Iq reference exceeded the true capability')
    port_errors = dict(applied_Iq_cap_excess_A=clip_error)
    if iq_requested is not None:
        req = finite(iq_requested, (n-1, 3), 'requested Iq reference')
        held = req.reshape(-1, stride, 3)
        held_err = float(np.max(abs(held - held[:, :1, :])))
        outer_err = float(np.max(np.maximum(abs(req[::stride])-received[:-1:stride], 0.)))
        applied_err = float(np.max(abs(iq_applied - np.clip(req, -true_cap[:-1], true_cap[:-1]))))
        check(max(held_err, outer_err, applied_err) < 1e-8, 'invalid outer hold / received cap / inner clip')
        port_errors.update(outer_held_Iq_error_A=held_err, requested_received_cap_excess_A=outer_err,
                           applied_Iq_reconstruction_error_A=applied_err)
    ok = (abs(angle) <= .05) & (abs(nu*180/np.pi) <= .05)
    after = ok[:-1] & (t[:-1] >= ref_end_s)
    edges = np.diff(np.r_[False, after, False].astype(np.int8))
    starts = np.flatnonzero(edges == 1); ends = np.flatnonzero(edges == -1)-1
    eligible = np.flatnonzero((ends-starts+1)*dt >= .2)
    first = None if not len(eligible) else float(t[starts[eligible[0]]] + .2)
    tail = int(np.searchsorted(t, ref_end_s)); bad = np.flatnonzero((t >= ref_end_s) & ~ok)
    if len(bad): tail = max(tail, int(bad[-1])+1)
    tail_time = None if tail >= n or t[-1]-t[tail] < .2 else float(t[tail]+.2)
    speed = float(abs(omega).max()*30/np.pi)
    current_failure = int(np.maximum(cur-true_cap, 0.)[keep].max() >= 2.)
    voltage_failure = int(vpk > bus_V/np.sqrt(3)+1e-8)
    speed_failure = int(speed >= 600.)
    terminal_rmse = float(np.sqrt(np.mean(angle[t >= t[-1]-1.]**2)))
    tracking_failure = int(abs(angle).max() >= 3 or terminal_rmse >= .2)
    failure = int(bool(current_failure or voltage_failure or speed_failure or tracking_failure or fallback_steps))
    metrics = dict(tau_peak_Nm=float(abs(tau).max()), angle_rmse_deg=float(np.sqrt(np.mean(angle**2))),
        current_peak_A=float(cur.max()), capacity_share_rms_Nm=float(np.sqrt(np.mean(share**2))),
        minimum_blade_speed_deg_s=float(nu.min()*180/np.pi),
        reverse_duration_s=float(np.sum(nu[:-1] < -.05*np.pi/180)*dt),
        common_excess_integral_Nms=float(excess.sum()*dt),
        common_excess_any_branch_s=float(np.any(excess > 1e-6, axis=1).sum()*dt),
        completion_observed=int(first is not None), tail_settled_observed=int(tail_time is not None),
        current_failure=current_failure, voltage_failure=voltage_failure, speed_failure=speed_failure,
        tracking_failure=tracking_failure, failure=failure, legacy_software_failure=failure,
        numeric_failure_steps=int(numerical_failure_steps), candidate_numeric_failures=int(candidate_numeric_failures),
        completion_confirmed_s=first, tail_settled_confirmed_s=tail_time)
    location = np.unravel_index(np.argmax(abs(tau)), tau.shape)
    evidence = dict(peak_locator=dict(sample=int(location[0]), t_s=float(t[location[0]]), branch=1+int(location[1]),
                                     signed_tau_Nm=float(tau[location])),
                    maximum_motor_rpm=speed, Vdq_peak_V=vpk, last_second_RMSE_deg=terminal_rmse,
                    fallback_steps=int(fallback_steps), **port_errors)
    return metrics, evidence, tau


def compare_paired(pairs):
    """No tolerated increase in excess, matching accepted G1. No ratio for zero baselines."""
    pairs = list(pairs)
    check(pairs and len({b['case_id'] for b, _ in pairs}) == len(pairs), 'missing/duplicate task')
    observables = ('tau_peak_Nm', 'angle_rmse_deg', 'current_peak_A', 'capacity_share_rms_Nm',
        'minimum_blade_speed_deg_s', 'reverse_duration_s', 'common_excess_integral_Nms',
        'common_excess_any_branch_s', 'legacy_software_failure', 'tail_settled_observed',
        'completion_observed', 'numeric_failure_steps', 'candidate_numeric_failures')
    for b, q in pairs:
        check(b['case_id'] == q['case_id'] and int(b['scenario_class']) == int(q['scenario_class']), 'not the same task')
        check(all(math.isfinite(float(r[k])) and (k == 'minimum_blade_speed_deg_s' or float(r[k]) >= 0)
                  for r in (b,q) for k in observables), 'invalid performance values')
    def n(r, k): return float(r[k])
    def avg(part, i, k): return float(np.mean([n(pair[i], k) for pair in part]))
    heavy = [(b, q) for b, q in pairs if int(b['scenario_class']) == 3]
    check(bool(heavy), 'missing registered heavy tasks')
    bh, qh = (avg(heavy, i, 'tau_peak_Nm') for i in (0, 1))
    reduction = 100*(1-qh/bh) if bh else None
    rules = dict(
        per_task_peak_harm_at_most_1=lambda b,q: n(q,'tau_peak_Nm') <= 1.01*n(b,'tau_peak_Nm')+1e-8,
        per_task_raw_RMSE_harm_at_most_5=lambda b,q: n(q,'angle_rmse_deg') <= 1.05*n(b,'angle_rmse_deg')+1e-10,
        no_new_legacy_failure=lambda b,q: n(q,'legacy_software_failure') <= n(b,'legacy_software_failure'),
        no_new_tail_completion_censoring=lambda b,q: n(q,'tail_settled_observed') >= n(b,'tail_settled_observed'),
        zero_numerical_failures=lambda b,q: n(q,'numeric_failure_steps')+n(q,'candidate_numeric_failures') == 0,
        actual_current_peak_harm_at_most_1=lambda b,q: n(q,'current_peak_A') <= 1.01*n(b,'current_peak_A')+1e-8,
        capacity_share_RMS_harm_at_most_5=lambda b,q: n(q,'capacity_share_rms_Nm') <= 1.05*n(b,'capacity_share_rms_Nm')+1e-8,
        reverse_extra_duration_at_most_10ms=lambda b,q: n(q,'reverse_duration_s') <= n(b,'reverse_duration_s')+.01+1e-12,
        reverse_speed_worsening_at_most_0p05_deg_s=lambda b,q: n(q,'minimum_blade_speed_deg_s') >= n(b,'minimum_blade_speed_deg_s')-.05-1e-12,
        excess_integral_not_increased=lambda b,q: n(q,'common_excess_integral_Nms') <= n(b,'common_excess_integral_Nms'),
        excess_any_duration_not_increased=lambda b,q: n(q,'common_excess_any_branch_s') <= n(b,'common_excess_any_branch_s'),
        first_completion_not_lost=lambda b,q: n(q,'completion_observed') >= n(b,'completion_observed'))
    defects = {key:[b['case_id'] for b,q in pairs if not test(b,q)] for key,test in rules.items()}
    gates = {key: not v for key,v in defects.items()}
    mean_b, mean_q = (avg(pairs, i, 'tau_peak_Nm') for i in (0, 1))
    gates.update(heavy_mean_peak_reduction_at_least_5=reduction is not None and reduction >= 5.,
                 all_mean_peak_not_increased=mean_q <= mean_b+1e-8)
    def summary(i):
        rows = [p[i] for p in pairs]
        out = {f'mean_{k}':avg(pairs,i,k) for k in observables[:8]}
        for k in ('legacy_software_failure','completion_observed','tail_settled_observed'):
            out[f'count_{k}'] = sum(int(n(r,k)) for r in rows)
        for k in ('completion_confirmed_s','tail_settled_confirmed_s'):
            values = [float(r[k]) for r in rows if r[k] is not None]
            out[f'mean_observed_{k}'] = float(np.mean(values)) if values else None
        return out
    return dict(tasks=len(pairs), heavy_tasks=len(heavy), heavy_mean_base_Nm=bh, heavy_mean_candidate_Nm=qh,
                heavy_mean_peak_reduction_percent=reduction,
                all_mean_peak_reduction_percent=100*(1-mean_q/mean_b) if mean_b else None,
                gates=gates, violated_tasks=defects, reference=summary(0), candidate=summary(1),
                trajectory_performance_pass=all(gates.values()))
