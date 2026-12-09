"""Explicit mechanism extension before any calibration/validation access."""
from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'src/+g1c';folder.mkdir(exist_ok=False)
s=(ROOT/'src/+g1/controller_step.m').read_text(encoding='utf-8')
s=s.replace("{'fast_supply','damped_supply'}","{'shape_zv','shape_zvd'}")
s=s.replace("d.g1_new_request_Nm=d.request;d.g1_damping_Nm=zeros(1,3);d.g1_vector_change_Nm=zeros(1,3);return", "d.g1_new_request_Nm=d.request;d.g1_damping_Nm=zeros(1,3);d.g1_vector_change_Nm=zeros(1,3);d.g1_shape_delay_s=0;d.g1_shaped_total_Nm=d.feasible;return")
begin=s.index('damping=zeros(3,1);');end=s.index('[at0,av0]',begin)
s=s[:begin]+"damping=zeros(3,1);\n"+s[end:]
begin=s.index('if activation==0,U=Ub;');end=s.index('% Preserve the frozen feasible-total feedback',begin)
s=s[:begin]+'''if ~isfield(s,'shape_delay')
 mm=sum(P.J.*P.N.^2);wn=sqrt(sum(P.k)*(1/mm+1/P.Jbeta));
 zeta=sum(P.c)*(1/mm+1/P.Jbeta)/(2*wn);assert(zeta>0&&zeta<1);
 delay=max(1,round(pi/(wn*sqrt(1-zeta^2))/dt));
 K=exp(-zeta*pi/sqrt(1-zeta^2));
 s.shape_delay=delay;s.shape_K=K;
 s.shape_history=repmat(base.feasible.total,2*delay+1,1);
end
[at,av]=bweek2.predict_nodes(y,tauhat,-J*z2command,P,s.nodes);
if activation==0,undamped=base;
else,[~,undamped]=bweek2.allocate_window(request,s.previous,cap,P,dt,at,av,s.nodes,Inf);end
s.shape_history=[undamped.feasible.total;s.shape_history(1:end-1)];
if activation==0,U=Ub;a=base;
else
 K=s.shape_K;delay=s.shape_delay;
 if strcmp(variant,'shape_zv')
  shaped=([1 K]/(1+K))*s.shape_history([1 1+delay]);
 else
  shaped=([1 2*K K^2]/(1+K)^2)*s.shape_history([1 1+delay 1+2*delay]);
 end
 shaped=(1-activation)*base.feasible.total+activation*shaped;
 shaped=max(sum(base.feasible.lower),min(sum(base.feasible.upper),shaped));
 [U,a]=bweek2.allocate_window(shaped,s.previous,cap,P,dt,at,av,s.nodes,Inf);
end
''' +s[end:]
s=s.replace('abs(request-a.feasible.total)','abs(request-undamped.feasible.total)',1)
s=s.replace("d.g1_new_request_Nm=request;d.g1_damping_Nm=damping';d.g1_vector_change_Nm=(U-Ub)';", "d.g1_new_request_Nm=request;d.g1_damping_Nm=damping';d.g1_vector_change_Nm=(U-Ub)';\nd.g1_shape_delay_s=s.shape_delay*dt;d.g1_shaped_total_Nm=a.feasible.total;")
(folder/'controller_step.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1/simulate.m').read_text(encoding='utf-8').replace('g1.controller_step(','g1c.controller_step(')
(folder/'simulate.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1/run_stage.m').read_text(encoding='utf-8').replace('g1.simulate(','g1c.simulate(')
s=s.replace("base=coord.case_config('C02');rows={};counter=0;", "if strcmp(stage,'modal_pilot'),test_g1c_regression(root,o,p.nodes_s);end\nbase=coord.case_config('C02');rows={};counter=0;")
(folder/'run_stage.m').write_text(s,encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace('g1.run_stage(', 'g1c.run_stage(')
(ROOT/'tools/run_stage_c.ps1').write_text(s,encoding='utf-8')
p=json.loads((ROOT/'config/protocol_round1.json').read_text(encoding='utf-8'))
p.update(version='G1_modal_mechanism_v3',stage=dict(split='development',indices=p['pilot_cases'],variants=['window_cost','shape_zv','shape_zvd']),protocol_extension='Explicitly supersedes the v2 method-round cap, keeps total development trajectory budget <=192 and every original performance gate. Basic tracking/completion works, but peak excitation requires a structural modal screen. No holdout outcomes accessed.',total_development_trajectory_budget=192,calibration_or_validation_accessed=False,modal_formula=dict(wn='sqrt(sum(k)*(1/sum(J*N^2)+1/Jbeta))',zeta='sum(c)*(1/sum(J*N^2)+1/Jbeta)/(2*wn)',delay='round(pi/(wn*sqrt(1-zeta^2))/motion_period)',K='exp(-zeta*pi/sqrt(1-zeta^2))',ZV='[1 K]/(1+K)',ZVD='[1 2K K^2]/(1+K)^2'),novelty_boundary='Classical ZV/ZVD input shaping is an existing method. This is a disclosed candidate combination with same-resource capacity-coordinated pitch control, not a claim to invent input shaping.',primary_sources=['https://web.mit.edu/shaping/www/singerpubs.html','https://www.sciencedirect.com/science/article/pii/S0005109803003832'],online_inputs_and_delay='Past clipped supply commands only; causal FIR on actuator command, never on original external beta reference',invalid_claims=['uncertain-plant robust safety from nominal input shaper','real-machine validation','reference-task relaxation'])
(ROOT/'config/protocol_modal.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for d in ['src','config','tests'] for q in sorted((ROOT/d).rglob('*')) if q.is_file()]
(ROOT/'evidence/modal_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('explicit modal protocol extension prepared; all prior source code preserved')
