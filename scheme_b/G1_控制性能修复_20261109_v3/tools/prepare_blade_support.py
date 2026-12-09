from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'src/+g1e';folder.mkdir(exist_ok=True)
assert not (folder/'controller_step.m').exists(),'Refuse to replace a previously prepared controller'
s=(ROOT/'src/+g1d/controller_step.m').read_text(encoding='utf-8')
s=s.replace("{'shape_fixed','shape_credit'}","{'blade_3','blade_5'}")
s=s.replace("d.g1_raw_cap_total_Nm=d.feasible;return", "d.g1_raw_cap_total_Nm=d.feasible;d.g1_blade_accel_est_rad_s2=NaN;d.g1_blade_load_est_Nm=NaN;return")
begin=s.index('fast_innovation=v-s.fast_z1;');end=s.index('authority=s.authority;',begin)
s=s[:begin]+'''% Fast support estimate uses only measured history and nominal mechanics.
elastic=P.k.*(y.theta./P.N-y.beta)+P.c.*(y.omega./P.N-y.beta_dot);
index=1;if strcmp(variant,'blade_5'),index=2;end
window=max(1,round(o.blade_window_s(index)/dt));
if ~isfield(s,'blade_history')
 s.blade_history=repmat(y.beta_dot,window,1);s.elastic_lpf=elastic;
 s.blade_load=0;s.mode_on=false;s.activation=0;
end
accel_est=(y.beta_dot-s.blade_history(end))/(window*dt);
s.blade_history=[y.beta_dot;s.blade_history(1:end-1)];
aa=exp(-P.observer_bandwidth*dt);s.elastic_lpf=aa*s.elastic_lpf+(1-aa)*elastic;
fused_tau=tauhat+elastic-s.elastic_lpf;
load_raw=sum(fused_tau)-P.Jbeta*accel_est-P.bbeta*y.beta_dot;
al=exp(-o.blade_load_bandwidth(index)*dt);s.blade_load=al*s.blade_load+(1-al)*load_raw;
cap=coord.capacity_bounds(reported,reported,P);
support=s.blade_load+friction;util=abs(support)/max(sum(cap.upper),1);
if util>=o.util_start,s.mode_on=true;elseif util<=o.util_off,s.mode_on=false;end
s.activation=s.activation+max(-dt/o.activation_ramp_s,min(dt/o.activation_ramp_s,double(s.mode_on)-s.activation));
activation=max(0,min(1,s.activation));
''' +s[end:]
s=s.replace('z2command=s.z2+activation*(s.fast_z2-s.z2);','z2command=s.z2+activation*(-s.blade_load/J-s.z2);')
s=s.replace("strcmp(variant,'shape_credit')",'true')
s=s.replace('lower_total=base.feasible.total-s.credit_Nms/dt;', 'reserve=J*o.credit_reserve_speed_deg_s*pi/180;\n  lower_total=base.feasible.total-max(0,s.credit_Nms-reserve)/dt;')
s=s.replace('d.g1_raw_cap_total_Nm=raw_cap_total;', 'd.g1_raw_cap_total_Nm=raw_cap_total;d.g1_blade_accel_est_rad_s2=accel_est;d.g1_blade_load_est_Nm=s.blade_load;')
(folder/'controller_step.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1d/simulate.m').read_text(encoding='utf-8').replace('g1d.controller_step(','g1e.controller_step(')
(folder/'simulate.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1d/run_stage.m').read_text(encoding='utf-8').replace('g1d.simulate(','g1e.simulate(').replace('o=g1.options(p);','o=g1e.options(p);')
s=s.replace("if strcmp(stage,'shaper_fix_pilot'),test_g1d_regression(root,o,p.nodes_s);end", "if strcmp(stage,'blade_support_pilot'),test_g1e_regression(root,o,p.nodes_s);end")
(folder/'run_stage.m').write_text(s,encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace('g1.run_stage(','g1e.run_stage(')
(ROOT/'tools/run_stage_e.ps1').write_text(s,encoding='utf-8')
p=json.loads((ROOT/'config/protocol_shaper_fix.json').read_text(encoding='utf-8'))
p.update(version='G1_realized_support_history_v4',stage=dict(split='development',indices=p['pilot_cases'],variants=['window_cost','blade_3','blade_5']),revision_reason='Paired D003 replay shows nominal same-state command credit stays nonnegative while actual paired electromagnetic supply impulse is about 173 Nms lower. A lower-latency support estimate from measured blade velocity history and complementary nominal branch torque is screened, with explicit reserve; neither credit nor predictor is called a true-plant certificate.',blade_velocity_windows_s=[.003,.005],blade_load_bandwidth_rad_s=[500,300],activation_utilization_off=.75,activation_ramp_s=.003,credit_reserve_speed_deg_s=p['guard']['reverse_speed_deg_s'],total_development_trajectory_budget=192,frozen_validation_remains_unexecuted=True,prior_negative_versions_retained=['pilot_round1b','pilot_round2','modal_pilot','shaper_fix_pilot'])
(ROOT/'config/protocol_blade_support.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for d in ['src','config','tests'] for q in sorted((ROOT/d).rglob('*')) if q.is_file()]
(ROOT/'evidence/blade_support_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('measured-history support candidates registered before their outcomes')
