from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
controller=ROOT/'src/+g1fast/controller_step.m'
before=controller.read_text(encoding='utf-8')
(ROOT/'evidence/fast_backend_pre_reserve_label.m').write_text(before,encoding='utf-8')
assert "{'blade_3','blade_5'}" in before
controller.write_text(before.replace("{'blade_3','blade_5'}","{'blade_3','blade_5','blade_r010'}"),encoding='utf-8')
p=json.loads((ROOT/'config/protocol_blade_support.json').read_text(encoding='utf-8'))
p.update(version='G1_observed_support_reserve_v5',stage=dict(split='development',indices=list(range(1,33)),variants=['blade_r010']),credit_reserve_speed_deg_s=.10,revision_reason='Development D023 reverse-speed harm nearly reaches the unchanged 0.05 deg/s limit. Screen twice that allowance as INTERNAL command-credit reserve, keeping all acceptance thresholds fixed. Native solver/cached propagation is mathematically equivalent and must pass sequential replay before new tasks.',development_extension_explicit=True,development_trajectory_budget_total=224,validation_primary_variants=['window_cost','selected_frozen_candidate'],validation_tasks=80,comparison_scope='80 full paired primary tasks. Earlier failed methods are historical/development references; no four-method claim on the fresh validation set.',total_planned_6s_trajectory_budget=dict(development=224,calibration=48,primary_validation=160,stress=32,pre_validation_refinement=8,total=472,previous_plan_total_with_optional_development=592),acceptance_thresholds_unchanged=True,new_holdout_outcomes_accessed=False)
(ROOT/'config/protocol_reserve.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace("g1.run_stage('$Stage','$Protocol');","test_fast_backend('$mr','$Protocol','blade_r010');g1fast.run_stage('$Stage','$Protocol');")
(ROOT/'tools/run_reserve_with_equivalence.ps1').write_text(s,encoding='utf-8')
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for d in ['src','config','tests','native'] for q in sorted((ROOT/d).rglob('*')) if q.is_file()]
(ROOT/'evidence/reserve_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('reserve-only refinement and equivalence preflight registered; primary independent comparison stays 80 paired tasks')
