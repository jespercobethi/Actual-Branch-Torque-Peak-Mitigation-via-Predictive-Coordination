from round_20261112_common import *
import evaluate_gates,control_metrics,independent_validation
verify_policy();assert read(RP/'development_decision.json')['joint_pass'];assert completed_process('round_20261112_development')
old_registry=read(G1/'config/split_registry.json');old=old_registry['rows'];used={int(r[k]) for r in old for k in ['plant_seed','noise_seed'] if k in r}
for registry in ['config/frozen_selected_control_v17.json','config/frozen_selected_control_v25.json']:
 q=read(ROOT/registry);b=q.get('new_control_seed_bases',q.get('new_seed_bases',{}))
 for stage,base in b.items():
  count=24 if stage=='calibration' else 16 if stage.startswith('stress') else 80
  used.update(int(base)+i for i in range(1,count+1));used.update(int(base)*1000+i for i in range(1,count+1))
new=[]
for group,base in PLAN['seed_bases'].items():
 for i in range(1,PLAN['counts'][group]+1):new.append(dict(stage=group,index=i,plant_seed=base+i,noise_seed=base*1000+i))
ids=[r[k] for r in new for k in ['plant_seed','noise_seed']];assert len(set(ids))==len(ids) and not set(ids)&used and max(ids)<2**32
write(EP/'seed_registry.json',dict(utc=utc(),rows=new,disjoint_from_registered_prior_seeds=True,before_generation=True,registered_prior_seed_count=len(used),first_two_failed_independent_splits_retained=True))
source_records=read(PLAN['policy_source_freeze'])['files']
files=[Path(q['path']) for q in source_records]+[Path(evaluate_gates.__file__),Path(control_metrics.__file__),Path(independent_validation.__file__),G1/'source_g0/dependency/week3_matlab/+bweek3/sample.m',G1/'src/+g1final/stress_case.m',G1/'config/stress_spec.json',RP/'development_decision.json',EP/'seed_registry.json']
frozen=dict(utc=utc(),status='POLICY_FROZEN_BEFORE_THIRD_INDEPENDENT_COHORT',policy=POLICY,build=PLAN['build'],no_actor_or_gate_tuning_after_freeze=True,seed_bases=PLAN['seed_bases'],counts=PLAN['counts'],source_files=[dict(path=str(p),sha256=sha(p)) for p in files],original_reference_PI_physical_resources_and_information_contract_unchanged=True,internal_shaper_delay_scale=.9,original_nominal_delay_input_unchanged=True,new_independent_results_cannot_change_this_policy=True,calibration_only_fits_diagnostic_intervals=True,controller_adopted=False)
write(EP/'frozen_policy.json',frozen)
text=(ROOT/'src/+freshv25/export_inputs.m').read_text(encoding='utf-8').replace('config/frozen_selected_control_v25.json',f'evidence/{RID}/frozen_policy.json').replace('recoverymargin_u625_m30',POLICY).replace('config/frozen_v25_calibration.json',f'evidence/{RID}/calibration_frozen.json').replace('3397100','3398100').replace('3397200','3398200').replace('3397300','3398300').replace('D:/B_fresh_inputs_20261111_v25',str(W/'inputs').replace('\\','/')).replace("'new_input_v25_' stage",f"'{RID}_input_' stage")
folder=ROOT/'src/+bround20261112';folder.mkdir(exist_ok=False);(folder/'export_inputs.m').write_text(text,encoding='utf-8')
for stage in ['calibration','acceptance']:(ROOT/'tools'/f'{RID}_export_{stage}_entry.m').write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));bround20261112.export_inputs('"+stage+"');\n",encoding='utf-8')
write(EP/'input_export_source_freeze.json',dict(utc=utc(),before_generation=True,files=[dict(path=str(p),sha256=sha(p)) for p in [folder/'export_inputs.m',ROOT/'tools'/f'{RID}_export_calibration_entry.m',ROOT/'tools'/f'{RID}_export_acceptance_entry.m']]))
print('ROUND_POLICY_AND_THIRD_SPLIT_FROZEN',flush=True)
