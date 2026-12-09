from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
study=json.loads((ROOT/'reports/monitor_study.json').read_text(encoding='utf-8'));weight=study['selected']['weight']
dst=ROOT/'src/+gmon';assert not (dst/'simulate.m').exists();dst.mkdir(exist_ok=True)
text=(ROOT/'src/+g1switch/simulate.m').read_text(encoding='utf-8')
text=text.replace('native_state=zeros(0,1);native_integral=zeros(2,3);','native_state=zeros(0,1);native_integral=zeros(2,3);monitor_state=zeros(0,1);')
text=text.replace('[iq,native_state,packet]=g1switch.step_frame(Y(k,:)\',[r.beta;r.speed],cr,cache,native_state);',"[iq,native_state,packet,monitor_state,mp,md]=gmon.step_frame(Y(k,:)',[r.beta;r.speed],cr,cache,native_state,monitor_state,options.monitor_weight);")
text=text.replace("di=g1switch.format_diag(packet,cache,variant);", "di=g1switch.format_diag(packet,cache,variant);di.g4_monitor_predictions=mp;di.g4_monitor_correction=md;di.g4_monitor_weight=options.monitor_weight;")
assert 'gmon.step_frame' in text
(dst/'simulate.m').write_text(text,encoding='utf-8')
config=dict(status='CAUSAL_DIAGNOSTIC_MONITOR_NOT_AN_ACTUATOR_CHANGE',weight=weight,nodes_s=[.001,.005,.01,.02,.03],
    margins_Nm=study['margins_Nm'],calibration_trajectories=study['source_trajectories'],calibration_scope='Old K24,V80 andS16 now observed calibration for this new monitor',
    monitor_study_sha256=hashlib.sha256((ROOT/'reports/monitor_study.json').read_bytes()).hexdigest(),
    independent_random_tasks=40,independent_random_base=3384300,independent_stress_tasks=16,independent_stress_base=3384400,
    original_actor_binary_unchanged=True,no_probability_or_hard_safety_certificate=True)
(ROOT/'config/monitor_config.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
print(json.dumps(config,indent=2))
