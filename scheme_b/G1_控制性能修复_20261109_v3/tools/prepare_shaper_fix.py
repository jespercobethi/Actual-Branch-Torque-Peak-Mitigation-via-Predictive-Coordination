from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'src/+g1d';folder.mkdir(exist_ok=False)
s=(ROOT/'src/+g1c/controller_step.m').read_text(encoding='utf-8')
s=s.replace("{'shape_zv','shape_zvd'}","{'shape_fixed','shape_credit'}")
s=s.replace("d.g1_shape_delay_s=0;d.g1_shaped_total_Nm=d.feasible;return", "d.g1_shape_delay_s=0;d.g1_shaped_total_Nm=d.feasible;d.g1_credit_Nms=0;d.g1_raw_cap_total_Nm=d.feasible;return")
s=s.replace("'fast_z1',v,'fast_z2',0,'previous'", "'fast_z1',v,'fast_z2',0,'credit_Nms',0,'previous'")
old='s.shape_history=[undamped.feasible.total;s.shape_history(1:end-1)];'
assert s.count(old)==1
s=s.replace(old,"% Capacity clip BEFORE the shaper; physical slew is enforced only AFTER it.\nraw_cap_total=max(sum(cap.lower),min(sum(cap.upper),request));\ns.shape_history=[raw_cap_total;s.shape_history(1:end-1)];")
old=""" if strcmp(variant,'shape_zv')
  shaped=([1 K]/(1+K))*s.shape_history([1 1+delay]);
 else
  shaped=([1 2*K K^2]/(1+K)^2)*s.shape_history([1 1+delay 1+2*delay]);
 end"""
assert old in s
s=s.replace(old," shaped=([1 K]/(1+K))*s.shape_history([1 1+delay]);")
old=' shaped=max(sum(base.feasible.lower),min(sum(base.feasible.upper),shaped));'
assert s.count(old)==1
s=s.replace(old,""" if strcmp(variant,'shape_credit')
  lower_total=base.feasible.total-s.credit_Nms/dt;
  upper_total=base.feasible.total+(J*P.max_pitch_rate-s.credit_Nms)/dt;
  shaped=max(lower_total,min(upper_total,shaped));
 end
 shaped=max(sum(base.feasible.lower),min(sum(base.feasible.upper),shaped));""")
old=" [U,a]=bweek2.allocate_window(shaped,s.previous,cap,P,dt,at,av,s.nodes,Inf);\nend\n% Preserve"
new=""" [U,a]=bweek2.allocate_window(shaped,s.previous,cap,P,dt,at,av,s.nodes,Inf);
 if strcmp(variant,'shape_credit')
  credit=s.credit_Nms+dt*(a.feasible.total-base.feasible.total);
  assert(credit>=-1e-7&&credit<=J*P.max_pitch_rate+1e-7,'g1:budget','Command impulse budget violated');
  s.credit_Nms=max(0,min(J*P.max_pitch_rate,credit));
 end
end
% Preserve"""
assert old in s;s=s.replace(old,new)
s=s.replace('d.g1_shape_delay_s=s.shape_delay*dt;d.g1_shaped_total_Nm=a.feasible.total;', 'd.g1_shape_delay_s=s.shape_delay*dt;d.g1_shaped_total_Nm=a.feasible.total;d.g1_credit_Nms=s.credit_Nms;d.g1_raw_cap_total_Nm=raw_cap_total;')
(folder/'controller_step.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1c/simulate.m').read_text(encoding='utf-8').replace('g1c.controller_step(','g1d.controller_step(')
(folder/'simulate.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1c/run_stage.m').read_text(encoding='utf-8').replace('g1c.simulate(','g1d.simulate(')
s=s.replace("if strcmp(stage,'modal_pilot'),test_g1c_regression(root,o,p.nodes_s);end", "if strcmp(stage,'shaper_fix_pilot'),test_g1d_regression(root,o,p.nodes_s);end")
s=s.replace('row.fast_activation_max=max([r.motion.g1_activation]);','row.fast_activation_max=max([r.motion.g1_activation]);row.budget_min_Nms=min([r.motion.g1_credit_Nms]);row.budget_max_Nms=max([r.motion.g1_credit_Nms]);')
(folder/'run_stage.m').write_text(s,encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace('g1.run_stage(','g1d.run_stage(')
(ROOT/'tools/run_stage_d.ps1').write_text(s,encoding='utf-8')
p=json.loads((ROOT/'config/protocol_modal.json').read_text(encoding='utf-8'))
p.update(version='G1_modal_capacity_order_fix_v3b',stage=dict(split='development',indices=p['pilot_cases'],variants=['window_cost','shape_fixed','shape_credit']),revision_reason='The first modal implementation fed the already slew-limited supply, relative to previous shaped execution, into its FIR. That recursively rate-limited its own target and greatly reduced supply. Fix: capacity-only clipping before FIR, enforce the original physical slew once after FIR. Compare with a nonnegative same-state baseline-relative command impulse account.',retained_negative_stage='modal_pilot',full_G1_gate_unchanged=True,development_budget_total=192)
(ROOT/'config/protocol_shaper_fix.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for d in ['src','config','tests'] for q in sorted((ROOT/d).rglob('*')) if q.is_file()]
(ROOT/'evidence/shaper_fix_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('capacity/slew ordering correction and paired mechanism comparison registered')
