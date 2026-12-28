"""Check signed native field power with flux increments on each stored interval."""
from pathlib import Path

import numpy as np

from g34_common import read
from h22_S_loss_precision_raw_v2 import (
    raw_columns, signed_loss_case as endpoint_energy_audit, source, write_new,
)


def signed_loss_case(native_result, watchdog_result):
    result = endpoint_energy_audit(native_result,watchdog_result)
    raw = read(native_result)["points"][0]
    dt = raw["dt_s"]
    n = round(raw["stop_s"]/dt)
    a = n//2
    col = raw_columns(Path(result["raw_waveform"]["path"]),raw["axes"],np.arange(n+1)*dt)
    t = col["time_s"][a:n+1]
    i = np.array([col[f"InputCurrent(Phase{k})"][a:n+1] for k in "ABC"])
    linkage = np.array([col[f"FluxLinkage(Phase{k})"][a:n+1] for k in "ABC"])
    voltage = raw["induction_sign_to_dlambda"]*np.array(
        [col[f"InducedVoltage(Phase{k})"][a+1:n+1] for k in "ABC"])
    deltas = np.diff(linkage,axis=1)
    dtime = np.diff(t)
    step_increment = voltage*dtime
    max_increment_disagreement = float(np.max(np.abs(step_increment-deltas)))
    increment_gate = max_increment_disagreement<=1e-9*max(1.,float(np.max(np.abs(deltas))))
    midpoint_current = .5*(i[:,:-1]+i[:,1:])
    from_flux = float(np.sum(midpoint_current*deltas)/(t[-1]-t[0]))
    from_voltage = float(np.sum(midpoint_current*step_increment)/(t[-1]-t[0]))
    assert abs(from_flux-from_voltage)<=1e-8*max(1.,abs(from_flux)), result["label"]
    mechanical = result["field_mechanical_W"]
    magnet = result["samples"]["PM_eddy_W"]["mean"]
    residual = from_flux-mechanical-magnet
    balance = abs(residual)/max(abs(from_flux),abs(mechanical),1.)
    gates=dict(result["gates"],interval_voltage_flux_increment_binding=increment_gate,field_balance=balance<=.05)
    return dict(result,legacy_endpoint_field_balance_relative=result["field_balance_relative"],
                legacy_endpoint_induction_electrical_W=result["field_induction_electrical_W"],
                interval_from_flux_W=from_flux,interval_from_native_voltage_W=from_voltage,
                interval_voltage_flux_max_disagreement_Wb=max_increment_disagreement,
                interval_field_residual_W=residual,field_balance_relative=balance,
                field_induction_electrical_W=from_flux,gates=gates,finite_case_numeric_pass=all(gates.values()))
