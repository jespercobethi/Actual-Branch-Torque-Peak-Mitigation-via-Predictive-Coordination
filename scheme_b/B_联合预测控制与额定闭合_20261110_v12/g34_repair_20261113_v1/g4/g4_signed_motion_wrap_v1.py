"""Recover physical angle across an AEDT whole-revolution jump without changing raw values."""
import math

import numpy as np

PERIOD = 2*math.pi
ANGLE_TOL = 1e-7


def validate_native_motion(raw, time, rpm):
    raw, time = np.asarray(raw), np.asarray(time)
    if raw.shape != time.shape or raw.ndim != 1 or len(raw)<2 or time[0] != 0:
        raise ValueError('Invalid native motion axis')
    if not np.isfinite(raw).all() or not np.isfinite(time).all() or not np.isfinite(rpm):
        raise ValueError('Nonfinite native motion')
    omega = float(rpm)*math.pi/30
    delta_t = np.diff(time)
    if np.min(delta_t)<=0 or np.max(abs(omega*delta_t))>=math.pi/2:
        raise ValueError('Signed motion not identifiable from those time steps')
    lifted = np.unwrap(raw, period=PERIOD)
    lifted -= PERIOD*np.rint(lifted[0]/PERIOD)
    # Confirm the same direction and branch using cumulative principal phase differences.
    increments = np.diff(raw)
    rebuilt = math.atan2(math.sin(raw[0]),math.cos(raw[0])) + np.r_[0.,np.cumsum(np.arctan2(np.sin(increments),np.cos(increments)))]
    method_difference=float(np.max(abs(lifted-rebuilt)))
    if method_difference>1e-10:
        raise ValueError('Ambiguous whole-revolution lift')
    expected = omega*time
    error = float(np.max(abs(lifted-expected)))
    local_error = float(np.max(abs(np.diff(lifted)-omega*delta_t)))
    fitted_rpm = float(np.polyfit(time,lifted,1)[0]*30/math.pi)
    if max(error,local_error)>=ANGLE_TOL or (omega and (np.diff(lifted)*omega<=0).any()):
        raise ValueError(f'Native position/signed speed mismatch: expected {rpm}, actual {fitted_rpm}, error {error}')
    return lifted, dict(position_error_rad=error,step_error_rad=local_error, signed_rpm_from_raw_angle=fitted_rpm,
                        full_turn_jumps=int(np.count_nonzero(abs(increments)>math.pi)),
                        two_independent_angle_lifts_agree_rad=method_difference,raw_position_unchanged=True)
