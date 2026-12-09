from pathlib import Path
import json,hashlib,zipfile,xml.etree.ElementTree as E
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,d):
    path=ROOT/p;assert not path.exists(),path
    path.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
plan=ROOT.parent/'B方案修复与验收计划_20261105_v1/方案B缺陷修复与目标验收计划.docx'
with zipfile.ZipFile(plan) as z:
    r=E.fromstring(z.read('word/document.xml'));ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    text='\n'.join(''.join(p.itertext()) for p in r.findall('.//w:p',ns))
(ROOT/'evidence/referenced_plan_text.txt').write_text(text,encoding='utf-8')
write('evidence/starting_sources.json',dict(plan_sha256=sha(plan),files=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sorted((ROOT/'source_g0').rglob('*')) if p.is_file()]))
registry=json.loads((OLD/'config/split_registry.json').read_text(encoding='utf-8'))
registry['scope']='Existing 32 observed tasks remain DEVELOPMENT ONLY. The 24/80/16 registered but never executed tasks remain untouched until stage gates.'
assert len(registry['rows'])==152 and len({r['plant_seed'] for r in registry['rows']})==152
write('config/split_registry.json',registry)
protocol=dict(version='G1_supply_transient_v2',date_jst='2026-11-08',user_request='开始修复G1：同资源原始任务下通过新独立验证降峰与不退化门槛',predecessor='后续修复_控制电磁与热验证_20261108_v1; G1 failed on heavy reduction/share/latency',method_revision_authorized_by_current_request=True,plant='exact frozen M_f with original 14-state/current/voltage/capacity/noise/RK4 model',resource_changes=False,external_reference_changes=False,controller_information=['measured theta/omega/id/iq/beta/beta_dot','received capacity report','nominal parameters and current/reference history'],forbidden_online=['plant true parameters','true branch torque','future load/capacity schedules','offline baseline trajectories'],nodes_s=[.001,.005,.01,.02,.03],limit_Nm=80000,guard=dict(raw_error_deg=.05,reverse_speed_deg_s=.05,load_utilization_max=.85),diagnostics=dict(output_tolerance_Nm=.02,vector_tolerance_Nm=.02,total_tolerance_Nm=.02),rounds_max=2,development_trajectory_budget_per_round=96,pilot_cases=[1,2,3,4,7,11,19,31],pilot_variants=['window_cost','fast_supply','damped_supply'],fast_observer_bandwidth_rad_s=120,activation_utilization_start=.85,activation_utilization_full=1.0,damping_rate_s_inv=8,initial_development_goal='original full task/peak gates before calibration; no claims from development as independent validation',calibration_tasks=24,validation_tasks=80,stress_tasks=16,validation_status='LOCKED_NOT_RUN',freeze_before_validation=['source','gains','calibration','metrics','tolerances','tasks','runtime'],primary_existing_gate=json.loads((ROOT/'config/original_acceptance.json').read_text(encoding='utf-8'))['existing_gate'],additional_performance_gates=json.loads((ROOT/'config/original_acceptance.json').read_text(encoding='utf-8'))['additional_proposed'],completion=dict(angle_deg=.05,speed_deg_s=.05,hold_s=.2),additional_absolute_tolerances='Set by pre-validation integration refinement; no post-validation adjustment',candidate_selection='Meet original task/peak and additional non-inferiority gates on all development tasks; otherwise no final validation',calibration='Policy-specific held-input residual audit only, never transferred from baseline as a guarantee',runtime='One original MATLAB long session per stage; capture actual natural OS exit; dedicated ASCII prefs; no GUI/manual exit')
write('config/protocol_round1.json',protocol)
print(json.dumps(dict(status='G1_PROTOCOL_V2_REGISTERED',development_tasks=32,unseen_validation_tasks=80,plant_or_task_changes=False)))
