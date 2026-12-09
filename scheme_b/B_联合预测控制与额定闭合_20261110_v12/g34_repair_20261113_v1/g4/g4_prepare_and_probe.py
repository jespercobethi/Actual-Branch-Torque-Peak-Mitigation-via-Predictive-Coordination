"""Produce auditable G4 bridge artifacts and bounded software development probes.

No Maxwell, no formal task generation, no old script import or modification.
Run with python -B; all TEMP/cache outputs must be under WORK.
"""
import copy
import json
import os
from pathlib import Path
import subprocess
from datetime import datetime, timezone

from g4_bridge import (ROOT, HERE, WORK, read_json, sha256, write_new_json,
                       source_verification, finite_bundle, read_mf_header,
                       public_frame, sampled_static, local_dq_derivative, formal_gate)


def main():
    active, model, integrity_before = source_verification()
    bundle = finite_bundle(active, model)
    out = WORK / "development/interface_probe_v1"
    out.mkdir(parents=True, exist_ok=False)
    write_new_json(out / "AH_finite_grouped_bundle.json", bundle)
    controller = read_json(ROOT / "config/active_controller_current.json")
    mf = read_mf_header(Path(controller["accepted_inputs"]) / "V001_calibrated_input.bin")
    write_new_json(out / "legacy_Mf_interface_audit.json", mf)

    protocol = {
        "schema": "B_G4_TWO_FACTOR_PENDING_V1", "status": "NOT_RELEASED",
        "motors": {"M_ref": {"design_id": bundle["design_id"],
                              "model_content_sha256": active["model_sha256"],
                              "G2_pass": True, "G3_conditional_pass": False,
                              "full_task_dynamic_map_validated": False,
                              "resource_contract_sha256": None}, "M_new": None},
        "combinations": ["M_ref/K_ref", "M_ref/K_new", "M_new/K_ref", "M_new/K_new"],
        "independent_task_count": 80, "physical_trajectory_count": 320,
        "four_classes_each": 20, "seed_bases": None,
        "four_combinations_equal_tuning_budget_frozen": False,
        "task_physics_and_gates_frozen": False,
        "seeds_frozen_before_formal_outcomes": False,
        "independent_80_tasks_sealed": False,
        "original_information_contract_verified": True,
        "all_actual_protection_metrics_defined": False,
        "formal_run_started": False,
        "resource_equality_fields": ["DC_bus", "phase_peak_current", "gear_ratio",
                                     "material_family", "space_envelope", "mass_budget",
                                     "cooling", "duty", "physical_protection"],
        "semantics": "Distinct same-resource motors are required; Mf vs AH is not a motor-gain experiment",
    }
    write_new_json(HERE / "g4_two_factor_protocol.pending.json", protocol)

    tests = []
    def check(name, condition, **detail):
        tests.append(dict(name=name, passed=bool(condition), **detail))
        if not condition:
            raise AssertionError(name)
    p = public_frame([0]*14, [0]*2, [80]*3)
    check("public_exact_three_fields", set(p)=={"raw14","reference2","received3"})
    for name, call in [
        ("public_future_injection_rejected", lambda: public_frame([0]*14,[0]*2,[80]*3, future_load=1)),
        ("public_wrong_sensor_size_rejected", lambda: public_frame([0]*13,[0]*2,[80]*3)),
        ("public_nonfinite_sensor_rejected", lambda: public_frame([float("nan")]*14,[0]*2,[80]*3)),
        ("unmeasured_dq_point_rejected", lambda: sampled_static(bundle,20,0,50)),
        ("unmeasured_temperature_rejected", lambda: sampled_static(bundle,70,0,80)),
    ]:
        try:
            call()
        except (ValueError,TypeError):
            check(name, True)
        else:
            check(name, False)
    gate = formal_gate(protocol)
    check("formal_gate_fails_closed", gate["formal_release"] is False)
    spoof = copy.deepcopy(protocol)
    spoof["motors"]["M_new"] = copy.deepcopy(spoof["motors"]["M_ref"])
    spoof["motors"]["M_new"]["design_id"] = "RENAMED_IDENTICAL_AH"
    check("renamed_identical_motor_rejected", "distinct_motor_models_required" in formal_gate(spoof)["missing_requirements"])
    check("finite_points_kept_all_55",len(bundle["static_points"])==55)
    check("full_2x2_jacobians_kept",all(abs(g["incremental_matrix_H"][0][1])>0 and abs(g["incremental_matrix_H"][1][0])>0 for g in bundle["temperature_groups"]))

    frozen = read_json(ROOT / "evidence/g1_reverse_repair_20261112_v36/frozen_policy.json")
    compiler = frozen["build"]["command"][0]
    exe = WORK / "build/g4_local_dq_probe_v1.exe"
    if exe.exists():
        raise FileExistsError(exe)
    cmd = [compiler,"cc","-target","x86_64-windows-gnu","-O2",
           "-fno-fast-math","-ffp-contract=off",str(HERE/"g4_local_dq_probe.c"),"-o",str(exe)]
    env = dict(os.environ, TEMP=str(WORK.parent/"_temp"), TMP=str(WORK.parent/"_temp"),
               ZIG_GLOBAL_CACHE_DIR=str(WORK/"cache_global"), ZIG_LOCAL_CACHE_DIR=str(WORK/"cache_local"))
    built = subprocess.run(cmd,capture_output=True,timeout=180,env=env)
    (out/"compile.stdout.log").write_bytes(built.stdout)
    (out/"compile.stderr.log").write_bytes(built.stderr)
    check("independent_C_compile",built.returncode==0,actual_exit_code=built.returncode)
    probes = []
    for temperature in (20,120):
        g = next(g for g in bundle["temperature_groups"] if g["temperature_C"]==temperature)
        s = sampled_static(bundle,temperature,0,60)
        ld,lq=s["lambda_dq_Wb"]
        mat = g["incremental_matrix_H"]
        for vd,vq,w in [(0,0,0),(10,20,0),(-10,40,20.943951023931955)]:
            values=[g["Rs_phase_ohm"],3,ld,lq,*mat[0],*mat[1],0,60,vd,vq,w,1]
            p=subprocess.run([str(exe),*[repr(v) for v in values]],capture_output=True,timeout=10,env=env)
            check(f"C_probe_exit_T{temperature}_{len(probes)}",p.returncode==0,actual_exit_code=p.returncode)
            c=json.loads(p.stdout)
            py=local_dq_derivative(g["Rs_phase_ohm"],3,ld,lq,mat,0,60,vd,vq,w)
            differences=[abs(x-y) for x,y in zip(py,c.values())]
            check(f"C_python_algebra_T{temperature}_{len(probes)}",max(differences)<1e-9,max_abs_difference=max(differences))
            probes.append(dict(temperature_C=temperature,static_point="Q60",vd=vd,vq=vq,omega=w,C_result=c,python_result=py))
    diagonal = [[model["temperature_parameter_groups"][0]["incremental_matrix_H"][0][0],0],
                [0,model["temperature_parameter_groups"][0]["incremental_matrix_H"][1][1]]]
    full = model["temperature_parameter_groups"][0]["incremental_matrix_H"]
    s=sampled_static(bundle,20,0,60);ld,lq=s["lambda_dq_Wb"]
    a=local_dq_derivative(model["Rs_phase_20C_ohm"],3,ld,lq,full,0,60,10,20,0)
    b=local_dq_derivative(model["Rs_phase_20C_ohm"],3,ld,lq,diagonal,0,60,10,20,0)
    check("cross_coupling_not_silently_dropped",max(abs(x-y) for x,y in zip(a[:2],b[:2]))>1)

    _,_,integrity_after=source_verification()
    check("protected_inputs_unchanged_after_build",integrity_after==integrity_before)
    write_new_json(out/"probe_rows.json",probes)
    write_new_json(out/"source_integrity.json",integrity_after)
    report = dict(utc=datetime.now(timezone.utc).isoformat(),
                  status="PASS_BOUNDED_SOFTWARE_BRIDGE_ONLY_G4_NOT_RELEASED",
                  Material_Passport=dict(type="code_experiment_result",mode="run",source="frozen_G1_G2",scope="bounded_interface_probe"),
                  tests=tests,tests_passed=len(tests),formal_gate=gate,
                  executable=str(exe),executable_sha256=sha256(exe),compiler_command=cmd,
                  all_formal_task_counts=0,new_statistical_units=0,Maxwell_started=False,
                  C_project_or_temporary_outputs=0,G4_pass=False,real_thermal_rating_pass=False,
                  limitations=["C/Python equation agreement is software algebra only",
                               "Q60 Jacobians are local static quantities; no full dynamic field map",
                               "No controller retuning, seed selection, task alteration or formal80 run"])
    write_new_json(out/"g4_bridge_probe_report.json",report)
    print(json.dumps({k:report[k] for k in ("status","tests_passed","formal_gate","executable")},ensure_ascii=False))


if __name__ == "__main__":
    main()
