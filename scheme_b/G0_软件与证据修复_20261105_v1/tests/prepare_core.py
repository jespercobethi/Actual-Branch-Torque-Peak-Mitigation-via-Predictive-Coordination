from pathlib import Path
import json,hashlib,difflib
base=Path(__file__).resolve().parent.parent
source=base.parent/'week4_20261026_v1'
work=base/'work'
p=work/'matlab/+bweek4/controller_step.m'
s=(source/'matlab/+bweek4/controller_step.m').read_text(encoding='utf-8-sig')
s=s.replace('previous_prediction,reported);margin=', 'previous_prediction,reported,o.guard);margin=')
s=s.replace('extra.task_block=q.raw_error_deg>o.guard.raw_error_deg||q.speed_deg_s<-o.guard.reverse_speed_deg_s||q.utilization>o.guard.load_utilization_max;', 'extra.task_block=q.task_block;')
anchor="s.w4_previous_prediction=d.b_node_predictions(:,1);s.w4_step=step;"
extra="""% G0 reporting repair: evaluate the final executed prediction, not the base allocator.
checked=bweek4.output_diagnostics(d.b_node_predictions,o.limit_Nm,margin,o.diagnostics.output_tolerance_Nm);
d.w4_allocator_limit_Nm=d.b_output_limit_Nm;
d.b_output_limit_Nm=checked.limit_Nm;
d.b_nominal_output_excess_Nm=checked.nominal_excess_Nm;
d.w3_tightened_excess_Nm=checked.tightened_excess_Nm;
d.w3_final_tight_hard_feasible=checked.tightened_satisfied&&~d.w3_numeric_failure;
d.w4_nominal_output_satisfied=checked.nominal_satisfied;
d.w4_tightened_output_satisfied=checked.tightened_satisfied;
d.w4_checked_constraint_count=checked.checked_inequalities;
d.w4_output_constraints_requested=~strcmp(variant,'window_cost')&&~strcmp(variant,'shadow');
d.w4_output_constraints_enforced=false;
d.w4_constraint_mode='checked_not_enforced';
if ismember(variant,{'govern_full','authority_base','reference_replay','request_replay'})
 d.w4_constraint_mode='candidate_uniform_slack';
 d.w4_output_constraints_enforced=~d.w3_numeric_failure&&d.w3_minimum_uniform_slack_Nm<=o.diagnostics.output_tolerance_Nm;
end
d.w4_total_intervened=extra.admitted; % Retain legacy total-change semantics.
d.w4_vector_intervention_known=true;d.w4_vector_intervened=false;d.w4_vector_delta_max_Nm=0;
if exist('Ub','var')
 effect=bweek4.intervention_metrics(U,Ub,extra.blend,o.diagnostics.vector_tolerance_Nm,o.diagnostics.total_tolerance_Nm);
 d.w4_vector_intervened=effect.vector_intervened;d.w4_vector_delta_max_Nm=effect.vector_difference_max_Nm;
elseif strcmp(variant,'govern_full')
 % A vector baseline is unavailable on this delegate path; never misreport unknown as zero.
 d.w4_vector_intervention_known=false;d.w4_vector_delta_max_Nm=NaN;
end
d.w4_vector_tolerance_Nm=o.diagnostics.vector_tolerance_Nm;d.w4_total_tolerance_Nm=o.diagnostics.total_tolerance_Nm;
d.w4_diagnostic_schema='G0_v1';
"""
assert anchor in s
s=s.replace(anchor,extra+'\n'+anchor)
p.write_text(s,encoding='utf-8')
p=work/'matlab/+bweek4/options.m';s=(source/'matlab/+bweek4/options.m').read_text(encoding='utf-8-sig')
s=s.replace("o=struct('limit_Nm'", "signature=bweek4.validate_calibration_contract(root,p);\no=struct('limit_Nm'")
s=s.replace('o.context_margin=[];',"o.contract_signature=signature;o.diagnostics=p.g0_diagnostics;\no.context_margin=[];")
p.write_text(s,encoding='utf-8')
p=work/'matlab/+bweek4/evaluate.m';s=(source/'matlab/+bweek4/evaluate.m').read_text(encoding='utf-8-sig')
s=s.replace('row.candidate_numeric_failures=', "row.vector_intervened_updates=sum([d.w4_vector_intervened]);\nrow.vector_intervention_unknown_updates=sum(~[d.w4_vector_intervention_known]);\nrow.total_intervened_updates=sum([d.w4_total_intervened]);\nrow.nominal_output_violating_updates=sum(~[d.w4_nominal_output_satisfied]);\nrow.tightened_output_violating_updates=sum(~[d.w4_tightened_output_satisfied]);\nrow.output_enforced_updates=sum([d.w4_output_constraints_enforced]);\nrow.candidate_numeric_failures=")
p.write_text(s,encoding='utf-8')
p=work/'matlab/freeze_week4_calibration.m';s=(source/'matlab/freeze_week4_calibration.m').read_text(encoding='utf-8-sig')
s=s.replace("'margin_Nm',1.10*mx,'global_margin_Nm',1.10*globalmax", "'margin_Nm',p.empirical_margin_inflation*mx,'global_margin_Nm',p.empirical_margin_inflation*globalmax")
s=s.replace('bweek2.write_json(out,report);disp(report);', "bweek2.write_json(out,report);\nbinding=struct('guard_signature',bweek4.contract_signature(p),'context_sha256',bweek4.sha256_file(out),...\n 'week3_margin_sha256',bweek4.sha256_file(fullfile(root,'config/week3_margin.json')),'provenance','EXPLICIT_NEW_CALIBRATION');\nbweek2.write_json(fullfile(root,'config/calibration_contract.json'),binding);disp(report);")
p.write_text(s,encoding='utf-8')
p=work/'config/protocol.json';q=json.loads((source/'config/protocol.json').read_text(encoding='utf-8-sig'))
q['g0_version']='B_G0_repair_v1';q['empirical_margin_inflation']=1.10
q['g0_diagnostics']={'output_tolerance_Nm':.02,'vector_tolerance_Nm':.02,'total_tolerance_Nm':.02}
p.write_text(json.dumps(q,ensure_ascii=False,indent=2),encoding='utf-8')
(work/'config/guard_contract.json').write_text(json.dumps(dict(schema='G0_guard_calibration_v1',canonical_source='protocol.json:guard',units=dict(raw_error_deg='deg',reverse_speed_deg_s='deg/s',load_utilization_max='ratio'),thresholds=q['guard'],semantics='Strict greater than boundaries; shared classification/admission; calibration signature required'),ensure_ascii=False,indent=2),encoding='utf-8')
files=[]
for p in sorted((work/'matlab').rglob('*.m')):
    old=source/p.relative_to(work)
    if old.exists() and p.read_bytes()!=old.read_bytes():
        files.append(str(p.relative_to(work)))
        patch=''.join(difflib.unified_diff(old.read_text(encoding='utf-8-sig').splitlines(True),p.read_text(encoding='utf-8-sig').splitlines(True),fromfile='frozen/'+p.relative_to(work).as_posix(),tofile='repair/'+p.relative_to(work).as_posix()))
        (base/'evidence'/('diff_'+p.stem+'.patch')).write_text(patch,encoding='utf-8')
print('Patched core only:',files)
