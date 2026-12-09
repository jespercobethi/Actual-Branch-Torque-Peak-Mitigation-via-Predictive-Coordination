"""Fail-closed G2 numerical export; no solver, controller, or G1 mutation.

Run only after the owned transient study has completed. This script independently
recomputes the retained CSV evidence and writes a NEW bundle under D2/P2. Native
reopen, dynamic H screening, and final storage/retention audits belong to root.
Existing output files are never overwritten. All staging files stay on D:.
"""
from __future__ import annotations

import sys
sys.dont_write_bytecode = True

import csv
import datetime as dt
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "g2_em_repair_20261113_v1"
D2, P2, E2 = ROOT / RUN_ID, ROOT / "reports" / RUN_ID, ROOT / "evidence" / RUN_ID
W2 = Path("E:/B_G2_em_20261113_v1")
DESIGN_ID = "H36P6_N38AH_DW465_310x180_G2_20261113_V2"
STEM = "G2_N38AH_V2"
READ_HASHES: dict[str, str] = {}
CURRENT_POINTER = None


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(2 ** 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    path = Path(path)
    raw = path.read_bytes()
    READ_HASHES[str(path)] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw.decode("utf-8-sig"))


def finite(value, label):
    require(bool(np.isfinite(np.asarray(value, dtype=float)).all()), "Nonfinite " + label)


def resolved_material_sources():
    """Resolve the retained legacy steel alias without changing executed definitions."""
    sources = {}
    for label, path in [("steel", W2 / "materials" / "DW465_50_source.json")] + [
            (f"PM_{temperature}C", W2 / "materials" / f"N38AH_{temperature}C.json")
            for temperature in [20, 80, 120]]:
        data = load_json(path)
        points = np.asarray(data["BH_points"], dtype=float)
        require(points.ndim == 2 and points.shape[1] == 2 and len(points) > 10,
                "Incomplete B-H source " + label)
        finite(points, "B-H source " + label)
        if label.startswith("PM_"):
            require(data["grade"] == "N38AH", "Material grade mismatch")
        library = Path(data["source"])
        expected = data["source_sha256"]
        require(library.is_file() and digest(library) == expected, "Material library changed: " + str(library))
        READ_HASHES[str(library)] = expected
        sources[label] = dict(curve_json=str(path), curve_sha256=digest(path),
                              installed_library=str(library), installed_library_sha256=expected,
                              BH_coordinate_order="H_A_per_m,B_T", points=len(points))
    receipt = ROOT.parent / "后续修复_控制电磁与热验证_20261108_v1" / "em" / "material_library_receipt.json"
    load_json(receipt)
    sources["legacy_steel_alias"] = dict(alias="em/material_library_receipt.json",
                                        resolved_receipt=str(receipt), receipt_sha256=digest(receipt),
                                        numerical_source=str(W2 / "materials" / "DW465_50_source.json"),
                                        original_executed_definition_unchanged=True)
    selection = load_json(D2 / "AH_material_selection_protocol.json")
    pdf = Path(selection["manufacturer_pdf"])
    require(pdf.is_file() and digest(pdf) == selection["manufacturer_pdf_sha256"], "AH manufacturer PDF changed")
    READ_HASHES[str(pdf)] = digest(pdf)
    sources["AH_manufacturer_datasheet"] = dict(path=str(pdf), sha256=digest(pdf),
                source_url="https://www.arnoldmagnetics.com/wp-content/uploads/2017/11/N38AH-151021.pdf",
                source_type="grade-level datasheet; not a real material batch certificate")
    return sources


def exact_true(document, key, label):
    require(document.get(key) is True, f"{label}.{key} must be boolean true")


def close(actual, expected, label, atol=1e-8, rtol=1e-7):
    finite(actual, label)
    finite(expected, label)
    require(bool(np.allclose(actual, expected, atol=atol, rtol=rtol)),
            f"Independent recalculation disagrees with {label}: {actual!r} != {expected!r}")


def protect_g1():
    protection = load_json(E2 / "protected_G1.json")
    require(len(protection["files"]) == 6, "Expected the six frozen G1 files")
    for item in protection["files"]:
        path = Path(item["path"])
        require(path.is_file() and digest(path) == item["sha256"], "G1 changed: " + str(path))
    return protection


def verify_reports():
    global CURRENT_POINTER
    require(ROOT.drive.upper() == "D:", "This export must run from the named D: project")
    pointer_path = P2 / "current_transient_result.json"
    require(pointer_path.is_file(), "A separately preserved current transient result pointer is required")
    CURRENT_POINTER = load_json(pointer_path)
    transient_path = Path(CURRENT_POINTER["path"])
    require(transient_path.is_relative_to(P2), "Transient pointer escaped the G2 report directory")
    require(digest(transient_path) == CURRENT_POINTER["sha256"], "Current transient result hash mismatch")
    transient = load_json(transient_path)
    require(transient.get("status") == "ROTATING_STUDY_COMPLETE", "Transient study not complete")
    exact_true(transient, "all_original_numerical_gates_pass", "transient")
    exact_true(transient, "G1_unchanged", "transient")
    required_audits = {"native_reopen_audit": "each_required_native_axis_complete",
                       "dynamic_H_screen": "source_project_unchanged",
                       "independent_csv_audit": "all_independent_csv_checks_pass",
                       "numerical_gate_audit": "G2_numerical_evidence_gates_pass"}
    for pointer_key, required_key in required_audits.items():
        require(pointer_key in CURRENT_POINTER, "Missing completed audit pointer: " + pointer_key)
        audit_path = Path(CURRENT_POINTER[pointer_key])
        require(audit_path.is_relative_to(P2), "Audit pointer escaped the G2 report directory")
        audit = load_json(audit_path)
        exact_true(audit, required_key, pointer_key)
        if pointer_key != "independent_csv_audit":
            exact_true(audit, "all_pass", pointer_key)
    protocol = transient["protocol"]
    require(protocol["design_id"] == DESIGN_ID, "Transient design_id mismatch")
    require(protocol["temperatures_C"] == [20, 120], "Unexpected rotating temperature domain")
    close(protocol["current_dq_A"], [0, 80], "rotating current domain")
    close(protocol["rpm"], 200, "rpm")
    close(protocol["torque_flux_change_limit"], .02, "torque/flux convergence gate")
    close(protocol["loss_change_limit"], .05, "loss convergence gate")
    studies = transient["temperature_studies"]
    require(len(studies) == 2 and {s["T_C"] for s in studies} == {20, 120},
            "Both distinct rotating temperatures are required")
    required_checks = {"periodic", "temporal", "spatial", "copper_R", "voltage",
                       "mean_torque_flux", "field_power_balance", "no_load_emf"}
    for study in studies:
        require(required_checks <= set(study["checks"]), "Missing temperature check")
        require(all(v is True for v in study["checks"].values()), "A temperature check failed")
        exact_true(study, "all_checks_pass", f"transient T={study['T_C']}")
    definitions = load_json(D2 / "motor_definition_v2_AH.json")
    geometric = load_json(D2 / "geometric_export_AH.json")
    require(definitions["design_id"] == geometric["design_id"] == DESIGN_ID,
            "AH definition/geometric export design_id mismatch")
    require(definitions["materials"]["magnet"]["grade"] == "N38AH", "Wrong PM grade")
    require(geometric.get("eligible_for_controller_parameter_replacement") is False,
            "G1 parameter backfill must remain prohibited")
    reports = {name: load_json(P2 / (name + ".json")) for name in
               ["AH_static_study", "material_coupon_AH", "sector_validation", "AH_anchor",
                "independent_stress", "motion_preflight_v2", "hot_boundary_preview",
                "material_grade_comparison"]}
    geometry_check_path = P2 / "root_AH_geometry_crosscheck_v2.json"
    if geometry_check_path.is_file():
        geometry_check = load_json(geometry_check_path)
        require(geometry_check["design_id"] == DESIGN_ID, "Independent geometry design_id mismatch")
        exact_true(geometry_check, "all_pass", "independent geometry arithmetic")
        exact_true(geometry_check, "G1_unchanged", "independent geometry arithmetic")
        require(len(geometry_check["checks"]) == 26 and all(c["passed"] is True for c in geometry_check["checks"]),
                "Independent geometry/winding arithmetic incomplete")
        reports["root_AH_geometry_crosscheck_v2"] = geometry_check
    static = reports["AH_static_study"]
    require(static["status"] == "AH_STATIC_STUDY_COMPLETE", "AH static study incomplete")
    for key in ["all_mesh_and_L_gates_pass", "all_temperature_holdouts_pass",
                "all_sampled_recoil_linearity_checks_pass", "G1_unchanged"]:
        exact_true(static, key, "AH static")
    require(len(static["points"]) >= 55, "Missing static points")
    for point in static["points"]:
        require(point["design_id"] == DESIGN_ID, "Static design_id mismatch")
        exact_true(point, "energy_converged", "static point")
        exact_true(point, "demag_postprocessing_complete", "static point")
        finite([*point["lambda_dq_Wb"], point["torque_Nm"],
                point["minimum_recoil_linearity_margin_A_m"]], "static point")
        require(point["minimum_recoil_linearity_margin_A_m"] >= 0, "AH sampled recoil screen failed")
    require(len(static["mesh_checks"]) == 3, "Missing static inductance temperature check")
    for check in static["mesh_checks"]:
        for key in ["positive_definite", "reciprocity_pass"]:
            exact_true(check, key, "static L check")
        if check["temperature_C"] in [20, 120]:
            exact_true(check, "mesh_pass", "static mesh check")
    require(bool(static["temperature_holdouts"]), "Missing 80C holdouts")
    for check in static["temperature_holdouts"]:
        exact_true(check, "passed", "80C holdout")
    for name in ["material_coupon_AH", "sector_validation", "AH_anchor", "independent_stress"]:
        exact_true(reports[name], "all_pass", name)
        exact_true(reports[name], "G1_unchanged", name)
    coupon = reports["material_coupon_AH"]
    require(len(coupon["points"]) == 6, "Missing AH material coupons")
    for point in coupon["points"]:
        exact_true(point, "B_pass", "coupon")
        exact_true(point, "H_pass", "coupon")
        require(abs(point["actual_mean_B_T"] - point["imposed_B_T"]) <= 1e-5,
                "Coupon B tolerance failed")
        require(abs(point["actual_mean_H_A_m"] - point["expected_H_A_m"]) <=
                max(1000., .02 * abs(point["expected_H_A_m"])), "Coupon H tolerance failed")
    require({(p["temperature_C"], p["imposed_B_T"]) for p in coupon["points"]} ==
            {(temperature, imposed) for temperature in [20, 120] for imposed in [0., .4, .8]},
            "AH coupon temperature/flux grid mismatch")
    for point in reports["sector_validation"]["points"]:
        exact_true(point, "flux_pass", "sector/full comparison")
        exact_true(point, "torque_pass", "sector/full comparison")
    for point in reports["AH_anchor"]["checks"]:
        exact_true(point, "passed", "AH sector/full anchor")
    stress = reports["independent_stress"]
    require(len(stress["rows"]) >= 6, "Missing independent stress quadratures")
    exact_true(stress, "source_project_unchanged", "stress")
    for point in stress["rows"]:
        exact_true(point, "passed", "stress row")
        relative = abs(point["stress_torque_Nm"] - point["native_torque_Nm"]) / max(abs(point["native_torque_Nm"]), 1.)
        require(relative <= .05, "Independent stress torque tolerance failed")
        close(relative, point["relative_error"], "stress relative error")
        require(digest(point["field_file"]) == point["sha256"], "Independent stress raw field hash changed")
    require(reports["motion_preflight_v2"]["status"].startswith("PASS"), "Motion binding preflight failed")
    # The UH failure is preserved and explained; it is not used to reject the AH design.
    require(reports["hot_boundary_preview"]["nominal_recoil_linearity_check_pass"] is False,
            "The original UH hot risk record must remain explicit")
    selection = load_json(D2 / "AH_material_selection_protocol.json")
    require(selection["new_design_id"] == DESIGN_ID and selection["selected"] == "N38AH",
            "AH selection provenance mismatch")
    exact_true(selection, "N38UH_failed_boundary_preserved", "material selection")
    return transient, definitions, geometric, reports, selection


class CsvAuditor:
    """Uses only raw phase columns/native torque and loss columns, not stored dq metrics."""

    def __init__(self, definition, geometric, static):
        self.pairs = definition["geometry"]["poles"] / 2
        self.rpm = 200.
        self.frequency = self.pairs * self.rpm / 60.
        self.period = 1. / self.frequency
        self.alpha = definition["materials"]["copper"]["alpha_R_per_K"]
        self.r20 = geometric["Rs_phase_20C_ohm"]
        length = 2 * definition["geometry"]["stack_length_mm"] / 1000
        self.active_fraction = length / (length + definition["winding"]["end_turn_extra_length_per_turn_m"])
        axis = load_json(D2 / "frozen_dq_axis_AH.json")["axis_d"]
        close(np.linalg.norm(axis), 1., "frozen d-axis norm")
        self.phi = math.atan2(axis[1], axis[0])
        self.static = {p["temperature_C"]: p for p in static["conditional_exports"]}
        self.cache = {}

    def read_csv(self, row):
        path = Path(row["waveform_csv"]) if row.get("waveform_csv") else Path(row["project"]).parent / (row["name"] + "_waveforms.csv")
        require(path.is_relative_to(W2), "Waveform outside authorized E: workspace")
        if str(path) not in self.cache:
            before = digest(path)
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                require(reader.fieldnames is not None, "Empty CSV")
                columns = list(reader.fieldnames)
                records = [[float(record[column]) for column in columns] for record in reader]
            matrix = np.asarray(records, dtype=float)
            require(matrix.ndim == 2 and len(matrix) > 4, "Insufficient waveform data")
            finite(matrix, "raw CSV")
            require(before == digest(path), "CSV changed during independent read")
            READ_HASHES[str(path)] = before
            self.cache[str(path)] = (dict(zip(columns, matrix.T)), before)
        if row.get("waveform_sha256"):
            require(self.cache[str(path)][1] == row["waveform_sha256"], "Unique-stop waveform hash changed")
        if row.get("native_axes_file"):
            axes_path = Path(row["native_axes_file"])
            require(axes_path.is_relative_to(W2) and digest(axes_path) == row["native_axes_sha256"],
                    "Native per-quantity axis evidence changed")
            axes = load_json(axes_path)
            exact_true(axes, "each_quantity_original_axis_checked", "native axes")
            exact_true(axes, "no_incomplete_axis_interpolation", "native axes")
            require(bool(axes["axes"]), "Empty native axis evidence")
            for entry in axes["axes"]:
                require(entry["complete_analysis_window"] is True and entry["same_complete_axis"] is True,
                        "Native source quantity has incomplete/different axis")
                require(entry["first_s"] <= 1e-9 and abs(entry["last_s"] - row["stop_s"]) < 1e-8,
                        "Native source quantity does not cover its solve")
        return path, self.cache[str(path)]

    def audit(self, row):
        path, (data, csv_hash) = self.read_csv(row)
        t = data["time_s"]
        stop = float(row["stop_s"])
        require(t[0] <= 1e-10 and t[-1] >= stop - 1e-8, "CSV does not cover the audited solve")
        take = t <= stop + 1e-9
        data = {k: v[take] for k, v in data.items()}
        t = data["time_s"]
        require(np.all(np.diff(t) > 0), "CSV time axis is not strictly increasing")
        close(np.diff(t), row["dt_s"], "CSV fixed timestep", atol=1e-10)
        close(t[-1], stop, "CSV stop", atol=1e-8)
        require(len(t) == row["saved_time_points"], "CSV point count mismatch")
        begin = stop - self.period
        half = self.period / 2
        window = (t >= begin - 1e-9) & (t <= stop + 1e-9)

        def average(values, left=begin, right=stop):
            use = (t >= left - 1e-9) & (t <= right + 1e-9)
            xx, yy = t[use], np.asarray(values)[use]
            require(len(xx) >= 4, "Insufficient samples in integration interval")
            close([xx[0], xx[-1]], [left, right], "Integration endpoints", atol=1e-8)
            return float(np.sum((yy[1:] + yy[:-1]) * np.diff(xx)) / (2 * (xx[-1] - xx[0])))

        currents = np.array([data[f"InputCurrent(Phase{ph})"] for ph in "ABC"])
        fluxes = np.array([data[f"FluxLinkage(Phase{ph})"] for ph in "ABC"])
        require(float(np.max(np.abs(np.sum(currents[:, window], axis=0)))) < 1e-3,
                "Actual phase currents contain an unexpected zero-sequence component")
        angle = self.pairs * data[row["position_expression"]] + self.phi
        angles = angle[None, :] + np.array([0., -2 * np.pi / 3, 2 * np.pi / 3])[:, None]

        def park(phases):
            return (2 / 3 * np.sum(phases * np.cos(angles), axis=0),
                    -2 / 3 * np.sum(phases * np.sin(angles), axis=0))

        id_, iq = park(currents)
        ld, lq = park(fluxes)
        for key, calculated in [("lambda_d_Wb", ld), ("lambda_q_Wb", lq), ("id_A", id_), ("iq_A", iq)]:
            close(calculated, data[key], "CSV derived " + key)
        torque = data[row["torque_expression"]]
        static_torque = abs(self.static[row["temperature_C"]]["static_Q80_torque_Nm"])
        waves = {row["torque_expression"]: torque, "CoreLoss": data["CoreLoss"],
                 "SolidLoss": data["SolidLoss"], "StrandedLoss": data["StrandedLoss"],
                 "lambda_d_Wb": ld, "lambda_q_Wb": lq}
        periodic = {}
        for key, values in waves.items():
            a = average(values, begin, stop - half)
            b = average(values, stop - half, stop)
            floor = static_torque if key == row["torque_expression"] else 1e-4
            periodic[key + "_mean_relative"] = abs(a - b) / max(abs(a), abs(b), floor)
            if key in [row["torque_expression"], "lambda_d_Wb", "lambda_q_Wb"]:
                later = (t >= stop - half - 1e-9) & (t <= stop + 1e-9)
                previous = np.interp(t[later] - half, t, values)
                scale = max(float(np.sqrt(np.mean(values[later] ** 2))),
                            static_torque if key == row["torque_expression"] else .001)
                periodic[key + "_wave_RMS_relative"] = float(np.sqrt(np.mean((previous - values[later]) ** 2)) / scale)
        require(set(periodic) == set(row["periodicity"]), "Unexpected periodicity metric set")
        for key in periodic:
            close(periodic[key], row["periodicity"][key], "periodicity " + key)
        periodic_pass = all(value <= .01 for value in periodic.values())
        require(periodic_pass == row["periodicity_pass"], "Independent periodicity verdict mismatch")
        current_mask = (t >= max(.0005, stop - half) - 1e-9)
        current_errors = [float(np.max(np.abs(id_[current_mask]))),
                          float(np.max(np.abs(iq[current_mask] - row["current_dq_A"]))) ]
        require(max(current_errors) < 1e-3, "Actual current binding failed")
        close(current_errors, [row["current_id_abs_max_A"], row["current_iq_error_max_A"]], "current errors")
        resistance = self.r20 * (1 + self.alpha * (row["temperature_C"] - 20))
        ractive = resistance * self.active_fraction
        induced = np.array([data[f"InducedVoltage(Phase{ph})"] for ph in "ABC"])
        derivative = np.diff(fluxes, axis=1) / np.diff(t)
        use_derivative = (t[1:] >= begin + 2 * max(np.diff(t))) & (t[1:] <= stop)
        errors = {sign: float(np.linalg.norm((sign * induced[:, 1:] - derivative)[:, use_derivative]))
                  for sign in [1, -1]}
        sign = min(errors, key=errors.get)
        require(sign == row["induction_report_sign_to_dlambda"], "Induction sign mismatch")
        e = sign * induced
        terminal = e + resistance * currents
        stationary_angles = np.array([0., -2 * np.pi / 3, 2 * np.pi / 3])[:, None]
        u_alpha = 2 / 3 * np.sum(terminal * np.cos(stationary_angles), axis=0)
        u_beta = 2 / 3 * np.sum(terminal * np.sin(stationary_angles), axis=0)
        torque_mean = average(torque)
        core, solid, copper = [average(data[key]) for key in ["CoreLoss", "SolidLoss", "StrandedLoss"]]
        # Check that the quantity labelled PM eddy really contains only the two PMs.
        for total, parts in [("SolidLoss", ["SolidLoss(PM0_R)", "SolidLoss(PM1_L)"]),
                             ("CoreLoss", ["CoreLoss(Stator)", "CoreLoss(RotorSteel)"])]:
            require(all(k in data for k in parts), "Missing per-object loss provenance")
            close(data[total][window], np.sum([data[k][window] for k in parts], axis=0), total + " object sum")
        pfield = average(np.sum(e * currents, axis=0))
        pmechanical = torque_mean * self.rpm * 2 * math.pi / 60
        field_error = abs(pfield - pmechanical - solid) / max(abs(pfield), abs(pmechanical), 1.)
        dq_torque = 1.5 * self.pairs * (ld * iq - lq * id_)
        close(dq_torque, data["dq_flux_torque_Nm"], "CSV dq torque")
        xx = t[window]
        omega = 2 * math.pi * self.frequency

        def fundamental(values):
            def integrate(yy):
                return float(np.sum((yy[1:] + yy[:-1]) * np.diff(xx)) / 2)
            return 2 * math.hypot(integrate(values * np.cos(omega * xx)),
                                  integrate(values * np.sin(omega * xx))) / (xx[-1] - xx[0])

        emf = fundamental(e[0, window])
        psi = fundamental(fluxes[0, window])
        calculated = dict(torque_average_Nm=torque_mean, torque_min_Nm=float(min(torque[window])),
                          torque_max_Nm=float(max(torque[window])), core_auxiliary_W=core,
                          PM_resolved_eddy_W=solid, copper_active_native_W=copper,
                          copper_total_geometric_W=1.5 * resistance * row["current_dq_A"] ** 2,
                          mean_lambda_d_Wb=average(ld), mean_lambda_q_Wb=average(lq),
                          mean_flux_dq_torque_Nm=average(dq_torque), phase_R_atT_ohm=resistance,
                          phase_R_active_atT_ohm=ractive,
                          full_terminal_voltage_vector_peak_V=float(max(np.hypot(u_alpha[window], u_beta[window]))),
                          field_electrical_power_W=pfield, field_mechanical_power_W=pmechanical,
                          field_power_balance_relative_error=field_error,
                          phase_backEMF_fundamental_peak_V=emf, phase_flux_fundamental_Wb=psi,
                          emf_vs_flux_derivative_relative_error=abs(emf - omega * psi) / max(emf, 1e-9))
        if row["current_dq_A"]:
            calculated["active_copper_R_relative_error"] = abs(copper / (1.5 * row["current_dq_A"] ** 2) - ractive) / ractive
            calculated["mean_torque_flux_relative_error"] = abs(average(dq_torque) - torque_mean) / max(abs(torque_mean), 1.)
        else:
            calculated["backEMF_vs_static_OC_flux_relative_error"] = abs(emf - omega * self.static[row["temperature_C"]]["psi_OC_Wb"]) / max(emf, 1e-9)
        for key, value in calculated.items():
            close(value, row[key], "reported " + row["name"] + " " + key)
        return dict(name=row["name"], temperature_C=row["temperature_C"], stop_s=stop,
                    dt_s=row["dt_s"], spatial_level=row["spatial_level"], current_dq_A=row["current_dq_A"],
                    raw_csv=str(path), raw_csv_sha256=csv_hash,
                    audited_prefix_points=len(t), periodicity=periodic, periodicity_pass=periodic_pass,
                    independently_recomputed=calculated,
                    source_quantity_original_time_axes_checked=bool(row.get("native_axes_complete")),
                    original_axis_scope=("Every original native quantity axis validated before export, and separately reopened" if row.get("native_axes_complete") else
                                         "CSV shares an exported axis; separate native readback required"))


def change_check(coarse, fine):
    a, b = coarse["independently_recomputed"], fine["independently_recomputed"]
    changes = {}
    for key in ["torque_average_Nm", "mean_lambda_d_Wb", "mean_lambda_q_Wb",
                "core_auxiliary_W", "PM_resolved_eddy_W", "copper_active_native_W"]:
        floor = 1e-4 if key.endswith("_W") else (.001 if "lambda" in key else 1.)
        changes[key] = abs(a[key] - b[key]) / max(abs(b[key]), floor)
    require(all(v <= (.05 if k.endswith("_W") else .02) for k, v in changes.items()),
            "Independent temporal/spatial convergence failed")
    return changes


def audit_transient(transient, definition, geometric, static):
    auditor = CsvAuditor(definition, geometric, static)
    require(bool(transient["points"]), "No rotating results")
    audits = [auditor.audit(row) for row in transient["points"]]
    accepted = {row["name"]: row for row in audits if row["periodicity_pass"]}
    require(len(accepted) >= 10, "Too few distinct converged rotating setups")
    summaries = []
    for study in sorted(transient["temperature_studies"], key=lambda s: s["T_C"]):
        temperature = study["T_C"]
        temporal = [a for a in accepted.values() if a["temperature_C"] == temperature and "_Q80_Time_" in a["name"]]
        temporal.sort(key=lambda a: a["dt_s"], reverse=True)
        require(len(temporal) >= 2, "At least two converged temporal levels required")
        expected_dts = transient["protocol"]["temporal_levels_s"][:len(temporal)]
        close([a["dt_s"] for a in temporal], expected_dts, "Visited temporal sequence", atol=1e-12)
        close(temporal[-1]["dt_s"], study["accepted_dt_s"], "Accepted dt", atol=1e-12)
        time_changes = change_check(temporal[-2], temporal[-1])
        spatial = [a for a in accepted.values() if a["temperature_C"] == temperature and "_Q80_Space" in a["name"]]
        spatial.append(temporal[-1])
        spatial.sort(key=lambda a: a["spatial_level"])
        require([a["spatial_level"] for a in spatial] == list(range(1, study["accepted_spatial_level"] + 1)),
                "Spatial levels must include 1, 2, and all refinements through accepted level")
        require(len(spatial) >= 3, "At least three distinct spatial levels required")
        close([a["dt_s"] for a in spatial], [study["accepted_dt_s"]] * len(spatial), "Common spatial dt", atol=1e-12)
        space_changes = change_check(spatial[-2], spatial[-1])
        require(study["rated_name"] == spatial[-1]["name"], "Rated name is not the accepted finest mesh")
        require(study["noload_name"] in accepted, "No accepted no-load case")
        no_load = accepted[study["noload_name"]]
        require(no_load["temperature_C"] == temperature and no_load["current_dq_A"] == 0,
                "No-load temperature/current mismatch")
        close([no_load["dt_s"], no_load["spatial_level"]],
              [study["accepted_dt_s"], study["accepted_spatial_level"]], "No-load accepted discretization")
        rated = spatial[-1]
        require(rated["current_dq_A"] == 80, "Rated current mismatch")
        results = rated["independently_recomputed"]
        for key in ["active_copper_R_relative_error", "mean_torque_flux_relative_error", "field_power_balance_relative_error"]:
            require(results[key] <= .05, "Independent rated crosscheck failed: " + key)
        require(results["full_terminal_voltage_vector_peak_V"] <= 200 / math.sqrt(3), "Independent rated voltage failed")
        for key in ["backEMF_vs_static_OC_flux_relative_error", "emf_vs_flux_derivative_relative_error"]:
            require(no_load["independently_recomputed"][key] <= .05, "Independent no-load EMF failed")
        summaries.append(dict(temperature_C=temperature, accepted_dt_s=study["accepted_dt_s"],
                              accepted_spatial_level=study["accepted_spatial_level"],
                              temporal_changes=time_changes, spatial_changes=space_changes,
                              rated=rated, no_load=no_load))
    return dict(all_independent_csv_checks_pass=True, audited_rows=audits,
                temperature_summaries=summaries,
                convergence_scope="Means of torque/dq flux/loss; not peak/ripple convergence",
                no_load_torque_repeatability_scale="Rated static torque normalization, not percent of cogging amplitude")


def static_exports(static):
    exported = []
    for temperature in [20, 80, 120]:
        points = [p for p in static["points"] if p["temperature_C"] == temperature and p["mesh_level"] == 3]
        by_name = {p["point"]: p for p in points}
        require({"OC", "Q80", "D60minus", "D60plus", "Q60minus", "Q60plus"} <= set(by_name),
                "Missing finest static finite-difference points")
        for name, expected in {"OC": [0, 0], "Q80": [0, 80], "D60minus": [-2, 60],
                               "D60plus": [2, 60], "Q60minus": [0, 58], "Q60plus": [0, 62]}.items():
            close([by_name[name]["id_A"], by_name[name]["iq_A"]], expected,
                  "Static finite-difference operating point " + name)
        psi = float(by_name["OC"]["lambda_dq_Wb"][0])
        d = (np.array(by_name["D60plus"]["lambda_dq_Wb"]) - by_name["D60minus"]["lambda_dq_Wb"]) / 4
        q = (np.array(by_name["Q60plus"]["lambda_dq_Wb"]) - by_name["Q60minus"]["lambda_dq_Wb"]) / 4
        matrix = np.column_stack([d, q])
        prior = next(e for e in static["conditional_exports"] if e["temperature_C"] == temperature)
        close(matrix, prior["incremental_L_at_Id0_Iq60_H"], "Incremental matrix", atol=1e-12)
        close(psi, prior["psi_OC_Wb"], "Static OC d-axis flux")
        symmetric = (matrix + matrix.T) / 2
        eigenvalues = np.linalg.eigvalsh(symmetric)
        require(min(eigenvalues) > 0, "Incremental matrix not positive definite")
        reciprocity = float(np.linalg.norm(matrix - matrix.T) / np.linalg.norm(matrix))
        require(reciprocity <= .05, "Incremental matrix reciprocity failed")
        apparent = []
        for point in points:
            if point["iq_A"] == 0 and point["id_A"] != 0:
                apparent.append(dict(point=point["point"], id_A=point["id_A"], iq_A=0,
                                     Ld_apparent_H=(point["lambda_dq_Wb"][0] - psi) / point["id_A"],
                                     definition="(lambda_d(Id,0)-lambda_d(0,0))/Id"))
            if point["id_A"] == 0 and point["iq_A"] != 0:
                apparent.append(dict(point=point["point"], id_A=0, iq_A=point["iq_A"],
                                     Lq_apparent_H=point["lambda_dq_Wb"][1] / point["iq_A"],
                                     definition="lambda_q(0,Iq)/Iq; tiny OC q offset retained in raw points"))
        exported.append(dict(temperature_C=temperature, OC_lambda_d_Wb=psi,
                             OC_lambda_q_Wb=by_name["OC"]["lambda_dq_Wb"][1],
                             incremental_matrix_H=matrix.tolist(),
                             incremental_operating_point=dict(id_A=0, iq_A=60, perturbation_A=2,
                                                              row_order=["lambda_d", "lambda_q"], column_order=["Id", "Iq"],
                                                              rotor_angle_mechanical_deg=0),
                             incremental_symmetric_eigenvalues_H=eigenvalues.tolist(),
                             incremental_reciprocity_relative_error=reciprocity,
                             apparent_inductances=apparent,
                             scope="Local nonlinear operating-point values; no global constant Ld/Lq identification"))
    return exported


def history_index():
    paths = set()
    for folder in [D2, P2, E2]:
        paths.update(p for p in folder.rglob("*") if p.is_file() and not p.name.startswith(STEM))
    paths.update((ROOT / "logs").glob("g2*"))
    paths.update((ROOT / "tools").glob("g2*.py"))
    paths.update((ROOT / "tools").glob("*g2*.ps1"))
    return [dict(path=str(p), bytes=p.stat().st_size, sha256=digest(p))
            for p in sorted(paths, key=lambda p: str(p).lower()) if p.is_file()]


def report_markdown(model, audit, inventory):
    risk = model["preserved_UH120_failure"]
    lines = ["## Material Passport", "", f"- design_id: `{DESIGN_ID}`",
             "- material_type: author numerical evidence; raw CSV independently recalculated",
             "- status: G2 numerical evidence gates pass; root final review and storage audit pending",
             "- provenance: immutable reports, native projects, raw field files and full waveform CSVs",
             "- permitted_use: conditional G2 numerical reference model only", "",
             "G2 数值导出已独立复核全部保留时序窗口、实际电流绑定、dq磁链、转矩、损耗、能量和周期性；"
             "仅在原生研究完整结束、全部温度及静态/材料/扇区/应力门槛为真后生成。"
             "已另行完成原生重开、各原生量独立时间轴覆盖及有限保存快照的H充分界筛查；"
             "本报告仍需 root 最终核对、状态签署和存储审计。", "",
             "N38UH 原方案的120 °C有限点筛查失败记录继续保留："
             f"最低投影 H={risk['minimum_H_parallel_A_m']:.6f} A/m，"
             f"所用线性边界={risk['linearity_boundary_H_A_m']:.6f} A/m，"
             f"裕量={risk['minimum_recoil_linearity_margin_A_m']:.6f} A/m。"
             "更换为预先记录的 N38AH 假设参考设计，不把旧风险改写为通过。", "",
             "| T / °C | Rs / Ω | OC λd / Wb | 增量 Ldd / mH | 增量 Lqq / mH |",
             "|---:|---:|---:|---:|---:|"]
    for entry in model["temperature_parameter_groups"]:
        matrix = entry["incremental_matrix_H"]
        lines.append(f"| {entry['temperature_C']} | {entry['Rs_phase_ohm']:.9g} | {entry['OC_lambda_d_Wb']:.9g} | {1000*matrix[0][0]:.9g} | {1000*matrix[1][1]:.9g} |")
    lines += ["", "增量矩阵含交叉项，工作点为 Id=0 A、Iq=60 A，中心差分扰动为±2 A，机械角0°。"
              "表观电感按各自电流工作点成组导出；几何惯量和质量仍属于假设几何计算。", "",
              "| T / °C | 转速 / rpm | Iq峰值 / A | 平均转矩 / N·m | 铁损 / W | PM涡流 / W | 含端部铜损 / W | 电压矢量峰值 / V |",
              "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for study in audit["temperature_summaries"]:
        row = study["rated"]["independently_recomputed"]
        lines.append(f"| {study['temperature_C']} | 200 | 80 | {row['torque_average_Nm']:.8g} | {row['core_auxiliary_W']:.8g} | {row['PM_resolved_eddy_W']:.8g} | {row['copper_total_geometric_W']:.8g} | {row['full_terminal_voltage_vector_peak_V']:.8g} |")
    lines += ["", "旋转数据仅覆盖20/120 °C、200 rpm、Id=0、Iq=0/80 A的有限数值点，不能称为完整损耗图或速度转矩包络。"
              "理想正弦电流驱动没有PWM、逆变器动态或实机认证。"
              "时间/空间收敛针对平均转矩、平均dq磁链及平均损耗，不证明峰值、脉动或电压峰值收敛。", "",
              "铜阻包含每匝0.35 m附加端部长度；电压计算为 e+Rs i，端部漏感按0 H处理。"
              "PM曲线与铜阻随所列温度变化；DW465钢BH/损耗参数与PM电阻率采用固定库值。"
              "铁损为不反馈场的辅助损耗，PM涡流已在场内计算，不重复扣减。"
              "无载齿槽转矩重复性以额定静态转矩归一化，不代表齿槽幅值本身的1%相对精度。", "",
              "G1控制器、Mf、入口、证书、pipeline及数据映射全部保持冻结。"
              "G3真实热额定和G4联合控制设计验收均未通过；不能以本数值输出替代。", "",
              "所有既有求解、查询、失败、受控取消及路径修复记录继续按原路径保留；"
              "本导出不删除、整理或覆盖这些历史。完整索引及SHA256位于JSON证书的 history_index。", "",
              f"本次独立重算 {len(audit['audited_rows'])} 个已记录求解窗口，历史索引 {len(inventory)} 个文件。", "",
              "动态H采用 H_parallel≥-|H|≥-max_PM|H| 的坐标系无关充分界，限于已保存时间快照和原生离散空间极值；"
              "并非连续时间或真实材料批次认证。", "",
              "原生数据与CSV：`E:/B_G2_em_20261113_v1`。root仍需完成最终哈希/存储审计及独立G2配置核对，再签署最终G2状态。", ""]
    return "\n".join(lines)


def main():
    protection = protect_g1()
    transient, definition, geometric, reports, selection = verify_reports()
    material_sources = resolved_material_sources()
    audit = audit_transient(transient, definition, geometric, reports["AH_static_study"])
    parameters = static_exports(reports["AH_static_study"])
    for entry in parameters:
        entry["Rs_phase_ohm"] = geometric["Rs_phase_20C_ohm"] * (1 + .00393 * (entry["temperature_C"] - 20))
    inventory = history_index()
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    static_points = [{key: p[key] for key in ["design_id", "temperature_C", "mesh_level", "point", "id_A", "iq_A",
                                             "lambda_dq_Wb", "torque_Nm", "minimum_recoil_linearity_margin_A_m"]}
                     for p in reports["AH_static_study"]["points"]]
    model = dict(schema_version=1, utc=now, design_id=DESIGN_ID,
                 evidence="HYPOTHETICAL_G2_NUMERICAL_REFERENCE_NOT_REAL_MACHINE_IDENTIFICATION",
                 status="NUMERICAL_INPUT_GATES_PASS_ROOT_FINAL_AUDIT_PENDING",
                 material_passport=dict(material_type="numerical model and raw-data recalculation",
                                        source_authority="frozen local Maxwell records", permitted_use="conditional G2 numerical reference"),
                 G2_final_pass=False, G2_numerical_input_gates_pass=True,
                 G3_real_thermal_rating_pass=False, G4_joint_control_design_pass=False,
                 G1_backfill_permitted=False, actual_material_batch_verified=False,
                 definition=definition, electrical_units=load_json(D2 / "electrical_unit_contract.json"),
                 resolved_material_sources=material_sources,
                 geometric_export=geometric, Rs_phase_20C_ohm=geometric["Rs_phase_20C_ohm"],
                 resistance_law="Rs(T)=Rs20*(1+0.00393*(T-20)); phase resistance including assumed end turns",
                 temperature_parameter_groups=parameters, static_dq_points=static_points,
                 rotating_sampled_capabilities=audit["temperature_summaries"],
                 rotor_inertia_geometric_kg_m2=geometric["rotor_inertia_kg_m2"],
                 modeled_component_masses_kg={k: geometric[k] for k in ["copper_mass_kg", "stator_steel_mass_kg", "rotor_steel_mass_kg", "magnet_mass_kg"]},
                 preserved_UH120_failure={k: reports["hot_boundary_preview"][k] for k in
                                         ["project", "minimum_H_parallel_A_m", "linearity_boundary_H_A_m",
                                          "minimum_recoil_linearity_margin_A_m", "nominal_recoil_linearity_check_pass", "scope"]},
                 AH_selection=selection,
                 limits=["Finite static dq points and rotating 200rpm/Id0/Iq0,80A at20/120C only",
                         "80C is a static held-out check, not a rotating loss map",
                         "Ideal sinusoidal prescribed currents; no PWM or inverter/controller validation",
                         "Steel/loss coefficients and PM resistivity are not identified temperature-dependent functions",
                         "Terminal e+Rs*i includes end-turn resistance but assumes zero external/end-turn leakage inductance",
                         "Convergence of mean quantities only; no proven peak/ripple convergence",
                         "Core loss auxiliary; PM eddy resolved in field; no PM double subtraction",
                         "Geometry-based J/masses and assumed cooling/mechanical loss are not manufactured measurements",
                         "Finite saved-snapshot H-parallel sufficient norm bound is not continuous-time or real-batch demagnetization certification",
                         "Root final review, hash/storage/retention audit and independent G2 configuration review pending"],
                 completed_native_dynamic_H_audits={key: CURRENT_POINTER[key] for key in
                                                    ["native_reopen_audit", "dynamic_H_screen", "independent_csv_audit", "numerical_gate_audit"]},
                 source_inputs=[dict(path=path, sha256=hash_) for path, hash_ in sorted(READ_HASHES.items())])
    certificate = dict(utc=now, design_id=DESIGN_ID,
                       status="G2_NUMERICAL_INPUTS_VERIFIED_EXPORT_PENDING_ROOT_FINAL_QA",
                       G2_final_pass=False, G2_numerical_input_gates_pass=True,
                       independent_csv_audit_pass=True, G1_unchanged=True,
                       G3_real_thermal_rating_pass=False, G4_joint_control_design_pass=False,
                       root_pending=["final artifact/hash/storage/retention audit",
                                     "independent G2 configuration review and overall G2 verdict"],
                       protected_G1=protection, history_index=inventory,
                       source_inputs=model["source_inputs"], raw_workspace=str(W2))
    model_path = D2 / (STEM + "_model.json")
    mat_path = D2 / (STEM + "_model.mat")
    loader_path = D2 / ("load_" + STEM + ".m")
    audit_path = P2 / (STEM + "_independent_csv_audit.json")
    report_path = P2 / (STEM + "_数值验收报告.md")
    cert_path = P2 / (STEM + "_数值验收证书.json")
    manifest_path = P2 / (STEM + "_export_manifest.json")
    targets = [model_path, mat_path, loader_path, audit_path, report_path, cert_path, manifest_path]
    for path in targets:
        require(path.is_relative_to(D2) or path.is_relative_to(P2), "Output escaped D2/P2")
        require(not path.exists() and not path.with_name(path.name + ".tmp").exists(), "Refuse to overwrite: " + str(path))
    # Check stable source bytes before any export is written. scipy imports no solver.
    for path, expected in READ_HASHES.items():
        require(digest(path) == expected, "Input changed during audit: " + path)
    protect_g1()
    from scipy.io import savemat
    model_text = json.dumps(model, ensure_ascii=False, indent=2, allow_nan=False)
    numeric_points = np.array([[p["temperature_C"], p["mesh_level"], p["id_A"], p["iq_A"],
                                *p["lambda_dq_Wb"], p["torque_Nm"], p["minimum_recoil_linearity_margin_A_m"]]
                               for p in static_points], dtype=float)
    rotating_numeric = []
    for s in audit["temperature_summaries"]:
        for name in ["rated", "no_load"]:
            row, values = s[name], s[name]["independently_recomputed"]
            rotating_numeric.append([s["temperature_C"], 200., 0., row["current_dq_A"],
                                     *[values[k] for k in ["torque_average_Nm", "torque_min_Nm", "torque_max_Nm", "core_auxiliary_W",
                                                          "PM_resolved_eddy_W", "copper_active_native_W", "copper_total_geometric_W",
                                                          "full_terminal_voltage_vector_peak_V", "field_electrical_power_W", "field_mechanical_power_W"]]])
    apparent_numeric = []
    for group in parameters:
        for point in group["apparent_inductances"]:
            apparent_numeric.append([group["temperature_C"], point["id_A"], point["iq_A"],
                                     point.get("Ld_apparent_H", float("nan")),
                                     point.get("Lq_apparent_H", float("nan"))])
    mat_data = dict(design_id=DESIGN_ID, Rs_phase_20C_ohm=geometric["Rs_phase_20C_ohm"],
                    temperature_C=np.array([p["temperature_C"] for p in parameters]),
                    Rs_phase_atT_ohm=np.array([p["Rs_phase_ohm"] for p in parameters]),
                    OC_lambda_d_Wb=np.array([p["OC_lambda_d_Wb"] for p in parameters]),
                    incremental_L_H=np.array([p["incremental_matrix_H"] for p in parameters]),
                    incremental_workpoint_IdIq_A=np.array([0., 60.]),
                    apparent_inductance_points=np.array(apparent_numeric),
                    apparent_columns="T_C,Id_A,Iq_A,Ld_secant_H,Lq_secant_H; NaN=not defined for that axis point",
                    rotor_inertia_geometric_kg_m2=geometric["rotor_inertia_kg_m2"],
                    static_dq_points=numeric_points,
                    static_columns="T_C,mesh_level,Id_A,Iq_A,lambda_d_Wb,lambda_q_Wb,torque_Nm,recoil_margin_A_m",
                    rotating_sampled_points=np.array(rotating_numeric),
                    rotating_columns="T_C,rpm,Id_A,Iq_A,Tmean_Nm,Tmin_Nm,Tmax_Nm,Pcore_aux_W,PPM_eddy_W,Pcu_active_W,Pcu_total_W,Uvector_peak_V,Pfield_W,Pmech_W",
                    model_json_utf8=np.frombuffer(model_text.encode("utf-8"), dtype=np.uint8),
                    G2_final_pass=np.uint8(0), G3_pass=np.uint8(0), G4_pass=np.uint8(0))
    mat_data.update({key: geometric[key] for key in ["copper_mass_kg", "stator_steel_mass_kg",
                                                   "rotor_steel_mass_kg", "magnet_mass_kg"]})
    loader = (f"function model = load_{STEM}()\n"
              "% Read-only G2 numerical bundle. Does not assign Mf or any controller variable.\n"
              f"model = load(fullfile(fileparts(mfilename('fullpath')), '{mat_path.name}'));\n"
              f"assert(strcmp(strtrim(model.design_id), '{DESIGN_ID}'), 'G2 design mismatch');\n"
              "assert(~logical(model.G2_final_pass), 'Inspect root final certificate separately');\n"
              "end\n")
    payloads = {model_path: model_text, loader_path: loader,
                audit_path: json.dumps(audit, ensure_ascii=False, indent=2, allow_nan=False),
                report_path: report_markdown(model, audit, inventory),
                cert_path: json.dumps(certificate, ensure_ascii=False, indent=2, allow_nan=False)}
    staged = {}
    for path in targets[:-1]:
        temp = path.with_name(path.name + ".tmp")
        if path == mat_path:
            savemat(str(temp), mat_data, appendmat=False, do_compression=True)
        else:
            temp.write_text(payloads[path], encoding="utf-8")
        staged[path] = temp
    for path, expected in READ_HASHES.items():
        require(digest(path) == expected, "Input changed while staging: " + path)
    protect_g1()
    for path, temp in staged.items():
        temp.rename(path)
    manifest = dict(utc=now, design_id=DESIGN_ID,
                    status="BUNDLE_COMPLETE_G2_FINAL_ROOT_QA_PENDING", G2_final_pass=False,
                    exports=[dict(path=str(path), bytes=path.stat().st_size, sha256=digest(path)) for path in targets[:-1]])
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(dict(status=manifest["status"], manifest=str(manifest_path), exports=manifest["exports"]), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(json.dumps(dict(status="FAILED_CLOSED_NO_G2_PASS", error=str(exc)), ensure_ascii=False), file=sys.stderr, flush=True)
        raise SystemExit(1)
