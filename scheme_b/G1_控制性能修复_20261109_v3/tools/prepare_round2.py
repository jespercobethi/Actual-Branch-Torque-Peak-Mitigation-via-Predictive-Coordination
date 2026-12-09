from pathlib import Path
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
for item in json.loads((ROOT/'evidence/round1_source_manifest.json').read_text(encoding='utf-8')):
    assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256'],item['path']
folder=ROOT/'src/+g1b';folder.mkdir(exist_ok=False)
s=(ROOT/'src/+g1/controller_step.m').read_text(encoding='utf-8')
s=s.replace("{'fast_supply','damped_supply'}","{'budget_12','budget_24'}")
s=s.replace("d.g1_new_request_Nm=d.request;d.g1_damping_Nm=zeros(1,3);d.g1_vector_change_Nm=zeros(1,3);return", "d.g1_new_request_Nm=d.request;d.g1_damping_Nm=zeros(1,3);d.g1_vector_change_Nm=zeros(1,3);d.g1_credit_Nms=0;d.g1_shaped_total_Nm=d.feasible;return")
s=s.replace("'z1',v,'z2',0,'fast_z1',v,'fast_z2',0,'previous'", "'z1',v,'z2',0,'fast_z1',v,'fast_z2',0,'credit_Nms',0,'previous'")
begin=s.index('damping=zeros(3,1);');end=s.index('[at0,av0]',begin)
s=s[:begin]+"damping=zeros(3,1);rate=12;if strcmp(variant,'budget_24'),rate=24;end\n"+s[end:]
begin=s.index('if activation==0,U=Ub;');end=s.index('% Preserve the frozen feasible-total feedback',begin)
s=s[:begin]+'''if activation==0
 U=Ub;a=base;undamped=base;
else
 [at,av]=bweek2.predict_nodes(y,tauhat,-J*z2command,P,s.nodes);
 [~,undamped]=bweek2.allocate_window(request,s.previous,cap,P,dt,at,av,s.nodes,Inf);
 relative=y.omega./P.N-y.beta_dot;
 damping=-activation*(P.J.*P.N.^2*rate.*relative)';
 shaped=undamped.feasible.total+sum(damping);
 % Only previously accumulated positive command impulse can pay a reduction.
 % This is a causal nominal account, not a true-plant safety certificate.
 credit_max=J*P.max_pitch_rate;
 lower_total=base.feasible.total-s.credit_Nms/dt;
 upper_total=base.feasible.total+(credit_max-s.credit_Nms)/dt;
 shaped=max(lower_total,min(upper_total,shaped));
 shaped=max(sum(base.feasible.lower),min(sum(base.feasible.upper),shaped));
 [U,a]=bweek2.allocate_window(shaped,s.previous,cap,P,dt,at,av,s.nodes,Inf);
 credit=s.credit_Nms+dt*(a.feasible.total-base.feasible.total);
 assert(credit>=-1e-7&&credit<=credit_max+1e-7,'g1:budget','Command impulse budget violated');
 s.credit_Nms=max(0,min(credit_max,credit));
end
''' +s[end:]
s=s.replace('abs(request-a.feasible.total)','abs(request-undamped.feasible.total)',1)
s=s.replace("d.g1_new_request_Nm=request;d.g1_damping_Nm=damping';d.g1_vector_change_Nm=(U-Ub)';", "d.g1_new_request_Nm=request;d.g1_damping_Nm=damping';d.g1_vector_change_Nm=(U-Ub)';\nd.g1_credit_Nms=s.credit_Nms;d.g1_shaped_total_Nm=a.feasible.total;")
(folder/'controller_step.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1/simulate.m').read_text(encoding='utf-8').replace('g1.controller_step(','g1b.controller_step(')
(folder/'simulate.m').write_text(s,encoding='utf-8')
s=(ROOT/'src/+g1/run_stage.m').read_text(encoding='utf-8').replace('g1.simulate(','g1b.simulate(')
s=s.replace("base=coord.case_config('C02');rows={};counter=0;", "if strcmp(stage,'pilot_round2'),test_g1b_regression(root,o,p.nodes_s);end\nbase=coord.case_config('C02');rows={};counter=0;")
s=s.replace('row.fast_activation_max=max([r.motion.g1_activation]);','row.fast_activation_max=max([r.motion.g1_activation]);row.budget_min_Nms=min([r.motion.g1_credit_Nms]);row.budget_max_Nms=max([r.motion.g1_credit_Nms]);')
(folder/'run_stage.m').write_text(s,encoding='utf-8')
s=(ROOT/'tools/run_stage.ps1').read_text(encoding='utf-8').replace('g1.run_stage(', 'g1b.run_stage(')
(ROOT/'tools/run_stage_b.ps1').write_text(s,encoding='utf-8')
p=json.loads((ROOT/'config/protocol_round1.json').read_text(encoding='utf-8'))
p.update(version='G1_supply_transient_v2_round2',round=2,stage=dict(split='development',indices=p['pilot_cases'],variants=['window_cost','budget_12','budget_24']),revision_reason='Round1 fast supply increases peaks; damping before capacity clipping is largely erased at saturation. Apply damping to clipped supply and constrain cumulative command debit by prior same-state baseline-relative credit.',budget_evidence_scope='Nominal commanded-input impulse, not actual input or independent baseline trajectory guarantee',budget_max='Jeq * original max_pitch_rate',method_tuning_after_round2='No tuning after calibration or unseen validation; failed development blocks final validation')
(ROOT/'config/protocol_round2.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
entries=[dict(path=q.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(q.read_bytes()).hexdigest()) for d in ['src','config','tests'] for q in sorted((ROOT/d).rglob('*')) if q.is_file()]
(ROOT/'evidence/round2_source_manifest.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2),encoding='utf-8')
print('new namespace and protocol prepared; original round1 code unchanged')
