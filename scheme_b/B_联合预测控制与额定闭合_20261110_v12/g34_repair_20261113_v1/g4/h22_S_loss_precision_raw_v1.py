"""Recalculate the finite native Maxwell endpoint and signed map evidence."""
import argparse
import csv
import hashlib
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import G2, W34, guard, read, sha, utc


WORK = W34 / "g4"
AXIS_FILE = G2 / "frozen_dq_axis_AH.json"
LOSS_QUANTITIES = {
    "stator_core_W": "CoreLoss(Stator)",
    "rotor_core_W": "CoreLoss(RotorSteel)",
    "PM_eddy_W": "SolidLoss",
    "native_winding_W": "StrandedLoss",
    "native_moving_torque_Nm": "Moving1.Torque",
    "total_core_W": "CoreLoss",
}


def write_new(path, value):
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as output:
        json.dump(value, output, ensure_ascii=False, indent=2, allow_nan=False)
        output.write("\n")


def source(path):
    return dict(path=str(path), sha256=sha(path))


def digest(values):
    return hashlib.sha256(np.asarray(values, dtype="<f8").tobytes()).hexdigest()


def raw_columns(waveform, axis_entries, expected_times):
    with waveform.open(encoding="utf-8-sig", newline="") as stream:
        records = csv.reader(stream)
        fields = next(records)
        assert len(set(fields)) == len(fields)
        values = np.asarray(list(records), dtype=float)
    assert values.shape == (len(expected_times), len(fields))
    assert np.all(np.isfinite(values))
    columns = dict(zip(fields, values.T))
    times = columns["time_s"]
    assert np.max(np.abs(times - expected_times)) < 1e-10
    assert len({entry["quantity"] for entry in axis_entries}) == len(axis_entries)
    time_hash = digest(times)
    for entry in axis_entries:
        assert entry["count"] == len(times) and times[0] == entry["first_s"] and times[-1] == entry["last_s"]
        assert time_hash == entry["native_axis_sha256"], entry["quantity"]
        assert digest(columns[entry["quantity"]]) == entry["native_values_sha256"], entry["quantity"]
    return columns


def rotor_frame(columns, kind, electrical_angle):
    a, b, c = [columns[f"{kind}(Phase{phase})"] for phase in "ABC"]
    alpha = (2 * a - b - c) / 3
    beta = (b - c) / math.sqrt(3)
    sin_theta = np.sin(electrical_angle)
    cos_theta = np.cos(electrical_angle)
    return np.array([alpha * cos_theta + beta * sin_theta, beta * cos_theta - alpha * sin_theta])


def verify_saved_H(bound):
    if bound is None:
        return dict(present=False, status="NOT_SAMPLED_IN_THIS_SOURCE", coverage_pass=False)
    margins = []
    for item in bound["rows"]:
        path = Path(item["field_file"])
        assert sha(path) == item["sha256"]
        value = float(path.read_text(encoding="utf-8-sig").splitlines()[-1].strip())
        assert np.isfinite(value) and value >= 0
        assert abs(value - item["max_H_norm_A_m"]) <= 1e-8
        margin = -value - item["recoil_linearity_boundary_A_m"]
        assert abs(margin - item["sufficient_margin_A_m"]) <= 1e-8
        margins.append(margin)
    assert margins and (min(margins) >= 0) == bound["all_pass"]
    return dict(present=True, status="FINITE_SAVED_NATIVE_EXTREMA_ONLY",
                coverage_pass=bool(min(margins) >= 0), minimum_margin_A_m=min(margins),
                sample_count=len(margins))


from g4_signed_motion_wrap_v1 import validate_native_motion


def signed_loss_case(native_result, watchdog_result):
    run = read(native_result)
    receipt = read(watchdog_result)
    assert run["status"] == "COMPLETE_SIGNED500_FINITE_LOSS_CASE"
    assert receipt["complete"] and receipt["actual_exit_code"] == 0
    assert Path(receipt["worker_result"]).resolve() == native_result.resolve()
    assert sha(receipt["log"]) == receipt["log_sha256"]
    project = Path(run["project"])
    assert sha(project) == run["project_sha256"]
    assert len(run["points"]) == 1
    row = run["points"][0]
    job = run["job"]
    dt = row["dt_s"]
    stop = row["stop_s"]
    assert abs(row["rpm"]) in (100, 200, 350, 500) and stop == .08*500/abs(row["rpm"])
    assert round(stop/dt) in (800,1600,3200)
    assert job["dt_s"] == dt and job["temperature_C"] == row["temperature_C"]
    assert job["tilt_deg"] == row["tilt_deg"] and job["points"][0]["rpm"] == row["rpm"]
    assert job["points"][0]["id_A"] == row["id_A"] and job["points"][0]["iq_A"] == row["iq_A"]
    assert row["mesh"] == dict(steel_mm=job["steel_mm"], gap_mm=job["gap_mm"])
    raw = Path(row["waveform_csv"])
    assert sha(raw) == row["waveform_sha256"]
    axes_file = native_result.parent / "native_quantity_axes.json"
    assert read(axes_file) == row["axes"]
    columns = raw_columns(raw, row["axes"], np.arange(round(stop / dt) + 1) * dt)
    times = columns["time_s"]
    omega = row["rpm"] * math.pi / 30
    position, motion_validation = validate_native_motion(columns["Moving1.Position"], times, row["rpm"])
    position_error = motion_validation["position_error_rad"]
    if row["rpm"] < 0:
        assert row["native_motion_validation"] == motion_validation
    phase = read(AXIS_FILE)["axis_d"]
    theta = 3 * position + math.atan2(phase[1], phase[0])
    current = rotor_frame(columns, "InputCurrent", theta)
    flux = rotor_frame(columns, "FluxLinkage", theta)
    current_error = np.max(np.abs(current - np.array([[row["id_A"]], [row["iq_A"]]])), axis=1)
    saved_current = np.array([columns["id_A"], columns["iq_A"]])
    saved_flux = np.array([columns["lambda_d_Wb"], columns["lambda_q_Wb"]])
    assert np.max(np.abs(current - saved_current)) < 1e-12
    assert np.max(np.abs(flux - saved_flux)) < 1e-12
    begin = round((stop*.5) / dt)
    middle = round((stop*.75) / dt)
    end = round(stop / dt)

    def average(vector, first=begin, last=end):
        timeval = times[first:last + 1]
        return float(np.trapezoid(vector[first:last + 1], timeval) / (timeval[-1] - timeval[0]))

    samples = {}
    for name, quantity in LOSS_QUANTITIES.items():
        data = columns[quantity]
        interval = data[begin:end + 1]
        samples[name] = dict(mean=average(data), minimum=float(interval.min()), maximum=float(interval.max()))
        claimed = row["quantities"][quantity]
        assert math.isclose(claimed["mean"], samples[name]["mean"], abs_tol=1e-10, rel_tol=1e-10)
        assert claimed["min"] == samples[name]["minimum"] and claimed["max"] == samples[name]["maximum"]
    periodicity = {}
    for quantity in ("Moving1.Torque", "CoreLoss", "SolidLoss", "StrandedLoss"):
        first = average(columns[quantity], begin, middle)
        second = average(columns[quantity], middle, end)
        periodicity[quantity] = abs(first - second) / max(abs(first), abs(second), 1 if quantity == "Moving1.Torque" else 1e-4)
    phase_currents = np.array([columns[f"InputCurrent(Phase{phase})"] for phase in "ABC"])
    phase_flux = np.array([columns[f"FluxLinkage(Phase{phase})"] for phase in "ABC"])
    native_voltage = np.array([columns[f"InducedVoltage(Phase{phase})"] for phase in "ABC"])
    derivative = np.diff(phase_flux, axis=1) / np.diff(times)
    signs = [-1, 1]
    sign = min(signs, key=lambda candidate: float(np.linalg.norm(
        candidate * native_voltage[:, begin:] - derivative[:, begin - 1:])))
    assert sign == row["induction_sign_to_dlambda"]
    electrical = average(np.sum(sign * native_voltage * phase_currents, axis=0))
    moving_power = samples["native_moving_torque_Nm"]["mean"] * omega
    pm_power = samples["PM_eddy_W"]["mean"]
    balance = abs(electrical - moving_power - pm_power) / max(abs(electrical), abs(moving_power), 1)
    assert abs(balance - row["field_power_balance_relative"]) < 1e-12
    assert max(abs(periodicity[key] - row["periodicity"][key]) for key in periodicity) < 1e-12
    rs20 = read(G2 / "geometric_export_AH.json")["Rs_phase_20C_ohm"]
    rs = rs20 * (1 + 0.00393 * (row["temperature_C"] - 20))
    copper = average(rs * np.sum(phase_currents ** 2, axis=0))
    assert math.isclose(copper, row["geometric_copper_total_W"], abs_tol=1e-8)
    part_core = float(np.max(np.abs(columns["CoreLoss"] - columns["CoreLoss(Stator)"] - columns["CoreLoss(RotorSteel)"])))
    part_pm = float(np.max(np.abs(columns["SolidLoss"] - columns["SolidLoss(PM0_R)"] - columns["SolidLoss(PM1_L)"])))
    min_loss = min(samples[key]["minimum"] for key in ("stator_core_W", "rotor_core_W", "PM_eddy_W"))
    gates = dict(current_and_position_binding=bool(max(current_error) < 0.001 and position_error < 1e-7),
                 periodicity=bool(max(periodicity.values()) <= 0.01),
                 field_balance=bool(balance <= 0.05),
                 loss_sign_and_native_object_partition=bool(min_loss >= -1e-10 and max(part_core, part_pm) < 1e-8))
    return dict(label=job["label"], tilt_deg=row["tilt_deg"], temperature_C=row["temperature_C"],
                rpm=row["rpm"], id_A=row["id_A"], iq_A=row["iq_A"], time_step_s=dt,
                mesh=row["mesh"], time_window_s=[stop*.5,stop], samples=samples,
                flux_mean_dq_Wb=[average(component) for component in flux],
                winding_geometric_mean_W=copper, phase_current_peak_A=float(np.max(np.abs(phase_currents))),
                field_balance_relative=balance, field_induction_electrical_W=electrical,
                field_mechanical_W=moving_power, periodicity_relative=periodicity,
                core_partition_residual_W=part_core, PM_partition_residual_W=part_pm,
                position_error_rad=position_error, native_motion_validation=motion_validation, dq_command_error_max_A=current_error.tolist(),
                H_snapshot_bound=verify_saved_H(row.get("saved_snapshot_H_sufficient_bound")),
                gates=gates, finite_case_numeric_pass=all(gates.values()),
                native_axis_value_hashes_exact=True,
                moving_torque_contains_PM_eddy=True, geometric_copper_separate=True,
                raw_waveform=source(raw), native_axes=source(axes_file), native_project=source(project),
                worker_result=source(native_result), watchdog_result=source(watchdog_result))


def main(output):
    guard()
    cases = []
    failures = []
    for version in (1, 2):
        for path in sorted((WORK / f"native_loss_v{version}").glob("*/worker_result.json")):
            receipt = WORK / f"loss_control_v{version}" / path.parent.name / "watchdog_result.json"
            if not receipt.exists():
                continue
            try:
                cases.append(signed_loss_case(path, receipt))
            except (AssertionError, OSError, KeyError, ValueError) as exc:
                failures.append(dict(source=source(path), error=repr(exc)))
    report = dict(schema="B_G4_NATIVE_SIGNED_LOSS_READONLY_AUDIT_V3", utc=utc(), auditor=source(Path(__file__)),
                  cases=cases, failed_source_checks=failures, complete_numeric_cases=sum(row["finite_case_numeric_pass"] for row in cases),
                  release=False, G4_pass=False, real_thermal_rating_pass=False,
                  scope="Native prescribed current endpoints. Temporal, mesh, signed speed/current and temperature coverage must be checked separately.")
    assert output.resolve().is_relative_to(WORK.resolve())
    write_new(output, report)
    print(f"NATIVE_AUDIT audited={len(cases)} numeric_pass={report['complete_numeric_cases']} failures={len(failures)} {output}", flush=True)
    guard()
    if not cases or failures or not all(row["finite_case_numeric_pass"] for row in cases):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    main(parser.parse_args().output)
