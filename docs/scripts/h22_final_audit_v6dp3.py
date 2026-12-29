"""Comprehensive read-only audit & SHA256 verification for H22 v6d_p3 (864 trials: C96_v2 + V80_v2/S16_v2 + Blocks A-E)."""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(r"E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag")
SREL = ROOT / "S_release"


def sha256_file(p: pathlib.Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(p: pathlib.Path):
    return json.loads(p.read_text(encoding="utf-8"))


def verify_ref(ref_obj):
    if not isinstance(ref_obj, dict) or "path" not in ref_obj or "sha256" not in ref_obj:
        return None
    p = pathlib.Path(ref_obj["path"])
    if not p.is_file():
        return {"path": str(p), "ok": False, "reason": "MISSING"}
    actual = sha256_file(p)
    return {"path": str(p), "ok": actual == ref_obj["sha256"], "sha256": actual}


def compact_block(b):
    pp = b.get("paired_performance") or {}
    ref = pp.get("reference") or {}
    cand = pp.get("candidate") or {}
    gates = pp.get("gates") or {}
    vtasks = pp.get("violated_tasks") or {}
    return {
        "block": b.get("block"),
        "T_C": b.get("T_C"),
        "gain_scale": b.get("gain_scale"),
        "registered_tasks": b.get("registered_tasks"),
        "complete_pairs": b.get("complete_pairs"),
        "full_complete": b.get("full_complete"),
        "per_policy": b.get("per_policy"),
        "failures": b.get("failures"),
        "heavy_tasks": pp.get("heavy_tasks"),
        "heavy_mean_base_Nm": round(pp["heavy_mean_base_Nm"], 2) if "heavy_mean_base_Nm" in pp else None,
        "heavy_mean_candidate_Nm": round(pp["heavy_mean_candidate_Nm"], 2) if "heavy_mean_candidate_Nm" in pp else None,
        "heavy_mean_peak_reduction_pct": round(pp["heavy_mean_peak_reduction_percent"], 4) if "heavy_mean_peak_reduction_percent" in pp else None,
        "all_mean_peak_reduction_pct": round(pp["all_mean_peak_reduction_percent"], 4) if "all_mean_peak_reduction_percent" in pp else None,
        "base_mean_tau_peak_Nm": round(ref["mean_tau_peak_Nm"], 2) if "mean_tau_peak_Nm" in ref else None,
        "cand_mean_tau_peak_Nm": round(cand["mean_tau_peak_Nm"], 2) if "mean_tau_peak_Nm" in cand else None,
        "base_mean_rmse_deg": round(ref["mean_angle_rmse_deg"], 5) if "mean_angle_rmse_deg" in ref else None,
        "cand_mean_rmse_deg": round(cand["mean_angle_rmse_deg"], 5) if "mean_angle_rmse_deg" in cand else None,
        "base_excess_int_Nms": round(ref["mean_common_excess_integral_Nms"], 2) if "mean_common_excess_integral_Nms" in ref else None,
        "cand_excess_int_Nms": round(cand["mean_common_excess_integral_Nms"], 2) if "mean_common_excess_integral_Nms" in cand else None,
        "base_rev_dur_s": round(ref["mean_reverse_duration_s"], 4) if "mean_reverse_duration_s" in ref else None,
        "cand_rev_dur_s": round(cand["mean_reverse_duration_s"], 4) if "mean_reverse_duration_s" in cand else None,
        "base_tail_settled": ref.get("count_tail_settled_observed"),
        "cand_tail_settled": cand.get("count_tail_settled_observed"),
        "gates_passed_count": sum(1 for v in gates.values() if v),
        "gates_total_count": len(gates),
        "gates": gates,
        "violated_counts": {k: len(v) for k, v in vtasks.items() if v},
    }


def main():
    p_dev = SREL / "H22_D_C_campaign_v2_p3/development_selection_v2_p3.json"
    p_cal = SREL / "H22_D_C_campaign_v2_p3/calibration_envelope_v2_p3.json"
    p_seed = SREL / "h22_v6dp3_seed_registration_v2.json"
    p_auth = SREL / "h22_qualified_plant_and_run_binding_v2_p3.json"
    p_vs = SREL / "h22_S_formal_VS_private_input_receipt_v3_p3.json"
    p_ind = SREL / "h22_S_independent_campaign_result_v2_p3.json"
    p_abl = SREL / "h22_S_ablation_robustness_result_v1_p3.json"

    dev, cal, vs, ind, abl = map(load_json, (p_dev, p_cal, p_vs, p_ind, p_abl))

    # Verify SHA256 of ALL 864 trial result.json files!
    refs_to_check = []
    for r in cal["records"]:
        refs_to_check.append(("C96_v2", r["result"], r["completed"]))
    for st, cd in ind["conditional_same_H22_cohorts"].items():
        for t in cd["trajectories"]:
            refs_to_check.append((f"ind_{st}", t["result"], t["completed"]))
    for g, b in abl["blockA_gain_ablation_S16_v2"].items():
        for r in b["records"]:
            refs_to_check.append((f"blockA_g{g}", r["result"], r["completed"]))
    for tk, b in abl["blockB_temp_sweep_S16_v2"].items():
        for r in b["records"]:
            refs_to_check.append((f"blockB_{tk}", r["result"], r["completed"]))
    for vk, b in abl["blockC_physics_ablation_S16_v2"].items():
        for r in b["records"]:
            refs_to_check.append((f"blockC_{vk}", r["result"], r["completed"]))
    for st, b in abl["blockD_posthoc_v1_matched_gain_diag"].items():
        for r in b["records"]:
            refs_to_check.append((f"blockD_{st}", r["result"], r["completed"]))
    for r in abl["blockE_hot_stress_large_V80_v2_T100"]["records"]:
        refs_to_check.append(("blockE_V80_T100", r["result"], r["completed"]))

    sha_ok = 0
    sha_fail = 0
    completed_total = 0
    failed_trials = []
    for grp, ref, comp in refs_to_check:
        chk = verify_ref(ref)
        if chk and chk["ok"]:
            sha_ok += 1
        else:
            sha_fail += 1
        if comp:
            completed_total += 1
        else:
            failed_trials.append({"group": grp, "path": ref["path"]})

    # Extract V003 posthoc risk @ 1.0 details specifically!
    v003_p3 = None
    for r in abl["blockD_posthoc_v1_matched_gain_diag"]["validation"]["records"]:
        if r["case"] == "V003":
            d3 = load_json(pathlib.Path(r["result"]["path"]))
            v003_p3 = {
                "completed": d3["completed"],
                "completed_steps": d3["completed_steps"],
                "first_failure": d3["first_failure"],
                "tau_peak_Nm": round(d3["metrics"]["tau_peak_Nm"], 2) if d3.get("metrics") else None,
                "angle_rmse_deg": round(d3["metrics"]["angle_rmse_deg"], 5) if d3.get("metrics") else None,
                "max_motor_rpm": round(d3["checks"]["maximum_motor_rpm"], 3) if d3.get("checks") else None,
                "current_peak_A": round(d3["metrics"]["current_peak_A"], 3) if d3.get("metrics") else None,
                "path": r["result"]["path"],
            }

    # Summarize P3-3 cohorts in same compact shape
    p3_cohorts = {}
    for st, cd in ind["conditional_same_H22_cohorts"].items():
        pp = cd["performance"]
        ref = pp["reference"]
        cand = pp["candidate"]
        gates = pp["gates"]
        vtasks = pp["violated_tasks"]
        max_rpms = {p: 0.0 for p in ("policy0_window", "risk_s45_e1000_a10")}
        for t in cd["trajectories"]:
            rj = load_json(pathlib.Path(t["result"]["path"]))
            max_rpms[t["policy"]] = max(max_rpms[t["policy"]], float(rj["checks"]["maximum_motor_rpm"]))
        p3_cohorts[st] = {
            "registered_tasks": cd["registered_tasks"],
            "complete_pairs": cd["complete_pairs"],
            "full_cohort_complete": cd["full_cohort_complete"],
            "max_motor_rpm": {k: round(v, 3) for k, v in max_rpms.items()},
            "heavy_tasks": pp["heavy_tasks"],
            "heavy_mean_base_Nm": round(pp["heavy_mean_base_Nm"], 2),
            "heavy_mean_candidate_Nm": round(pp["heavy_mean_candidate_Nm"], 2),
            "heavy_mean_peak_reduction_pct": round(pp["heavy_mean_peak_reduction_percent"], 4),
            "all_mean_peak_reduction_pct": round(pp["all_mean_peak_reduction_percent"], 4),
            "base_mean_tau_peak_Nm": round(ref["mean_tau_peak_Nm"], 2),
            "cand_mean_tau_peak_Nm": round(cand["mean_tau_peak_Nm"], 2),
            "base_mean_rmse_deg": round(ref["mean_angle_rmse_deg"], 5),
            "cand_mean_rmse_deg": round(cand["mean_angle_rmse_deg"], 5),
            "base_excess_int_Nms": round(ref["mean_common_excess_integral_Nms"], 2),
            "cand_excess_int_Nms": round(cand["mean_common_excess_integral_Nms"], 2),
            "base_rev_dur_s": round(ref["mean_reverse_duration_s"], 4),
            "cand_rev_dur_s": round(cand["mean_reverse_duration_s"], 4),
            "gates_passed_count": sum(1 for v in gates.values() if v),
            "gates_total_count": len(gates),
            "gates": gates,
            "violated_counts": {k: len(v) for k, v in vtasks.items() if v},
            "host_cycle_timings": cd["host_cycle_timings"],
        }

    out = {
        "total_trials_checked": len(refs_to_check),
        "total_trials_completed": completed_total,
        "total_trials_failed": len(failed_trials),
        "failed_trials": failed_trials,
        "sha256_checked": sha_ok + sha_fail,
        "sha256_ok": sha_ok,
        "sha256_fail": sha_fail,
        "receipt_hashes": {
            name: {"path": str(p), "sha256": sha256_file(p)}
            for name, p in [
                ("dc_dev_p3", p_dev),
                ("dc_cal_p3", p_cal),
                ("seed_reg_v2", p_seed),
                ("auth_v2", p_auth),
                ("vs_inputs_p3", p_vs),
                ("independent_campaign_p3", p_ind),
                ("ablation_p3", p_abl),
            ]
        },
        "p3_selection": dev["selected"],
        "p3_c96_all_complete": cal["all_numerically_complete"],
        "p3_vs_export_rc": vs["actual_exit_code"],
        "p3_independent_completed_all_registered_pairs": ind["completed_all_registered_pairs"],
        "p3_independent_cohorts": p3_cohorts,
        "blockA_gain_ablation_S16_v2": {g: compact_block(b) for g, b in abl["blockA_gain_ablation_S16_v2"].items()},
        "blockB_temp_sweep_S16_v2": {t: compact_block(b) for t, b in abl["blockB_temp_sweep_S16_v2"].items()},
        "blockC_physics_ablation_S16_v2": {v: compact_block(b) for v, b in abl["blockC_physics_ablation_S16_v2"].items()},
        "blockD_posthoc_v1_matched_gain_diag": {st: compact_block(b) for st, b in abl["blockD_posthoc_v1_matched_gain_diag"].items()},
        "blockD_V003_v1_risk_gain1p0_check": v003_p3,
        "blockE_hot_stress_large_V80_v2_T100": compact_block(abl["blockE_hot_stress_large_V80_v2_T100"]),
    }

    dest = pathlib.Path(r"C:\Users\xuan1\.gemini\antigravity\brain\eb74a44d-c8fe-4c09-9a85-a359281f3cda\scratch\h22_final_audit_v6dp3.json")
    dest.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
