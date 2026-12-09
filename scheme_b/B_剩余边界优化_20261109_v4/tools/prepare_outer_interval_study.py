from pathlib import Path
import json,hashlib,datetime
import numpy as np
from scipy.io import savemat
root=Path(__file__).resolve().parents[1]
frozen=json.loads((root/'evidence/monitor_frozen.json').read_text(encoding='utf-8'))
for f in frozen['files']:assert hashlib.sha256((root/f['path']).read_bytes()).hexdigest()==f['sha256']
config=json.loads((root/'config/monitor_config.json').read_text(encoding='utf-8'));h=config['nodes_s']
table={name:np.array([[config[key][str(ctx)][str(node)] for node in h] for ctx in [1,2]]) for name,key in [('legacy','expanded_legacy_margins_Nm'),('complementary','margins_Nm')]}
target=root/'config/outer_interval_coefficients.mat';assert not target.exists();savemat(target,dict(c=table),do_compression=False)
protocol=dict(status='PREREGISTERED_BEFORE_NEW40_OUTER_INTERVAL_TASKS',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    point_forecast='Frozen complementary monitor eta1; actuator remains frozen original blade_handoff',
    formula=dict(lower='min(legacy_prediction-expanded_legacy_margin, complementary_prediction-complementary_margin)',upper='max(legacy_prediction+expanded_legacy_margin, complementary_prediction+complementary_margin)'),
    containment_proof='min lower endpoints <= each original lower endpoint, and max upper endpoints >= each original upper endpoint. Thus both empirical intervals are subsets of the outer hull, without using any true residual.',
    novelty='Elementary interval union hull; no claim to invent this operation or obtain a probability or physical safety certificate',
    old56_roles='Observed during this wrapper decision; not the independent acceptance of the new outer-hull rule',
    margins_recalibrated_or_enlarged_from_old56_errors=False,additional_tuning_parameters=0,
    random_tasks=24,random_seed_base=3385800,stress_tasks=16,stress_seed_base=3385900,random_prefix='R',stress_prefix='Q',
    sampling_and_stress_rules='Original bweek3.sample and frozen g1final.stress_case, original raw task and same resource/model distributions',
    validation='Policy/source/coefficients frozen before new tasks; count all cases/nodes, including unavailable-domain features, and retain all misses. Zero observed node misses target unchanged. No retuning after outcomes.',
    scope='Selected unchanged actor only; not paired G1 performance validation;40 new units, never a5percentcontrolclaim',
    nodes_s=h,node_tolerance_Nm=.02,feature_domains='Original frozen observed_feature_domains; unknown and out-of-range logged separately',
    width_tradeoff_required=True,changed_controller_development_cap_not_consumed=True,
    original_config_sha256=hashlib.sha256((root/'config/monitor_config.json').read_bytes()).hexdigest(),coefficient_table_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
(root/'config/outer_interval_study_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
fresh=(root/'src/+gmonver/run_fresh.m').read_text(encoding='utf-8')
fresh=fresh.replace('results/fresh_monitor_versioned','results/fresh_outer_interval').replace('evidence/versioned_producer_progress','evidence/outer_interval_progress')
fresh=fresh.replace("m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));", "m=jsondecode(fileread(fullfile(root,'config/monitor_config.json')));spec=jsondecode(fileread(fullfile(root,'config/outer_interval_study_protocol.json')));table=load(fullfile(root,'config/outer_interval_coefficients.mat'),'c');")
fresh=fresh.replace("n=m.independent_random_tasks;seed=m.independent_random_base;prefix='W'", "n=spec.random_tasks;seed=spec.random_seed_base;prefix='R'")
fresh=fresh.replace("n=m.independent_stress_tasks;seed=m.independent_stress_base;prefix='T'", "n=spec.stress_tasks;seed=spec.stress_seed_base;prefix='Q'")
needle="row=bweek4.evaluate(r,'blade_handoff',o);"
assert fresh.count(needle)==1
fresh=fresh.replace(needle,"for mi=1:numel(r.motion),[lo,hi]=gbounds.forecast_intervals(r.motion(mi).b_node_predictions,r.motion(mi).g4_monitor_predictions,r.motion(mi).w4_context,table.c);r.motion(mi).g4_outer_lower_Nm=lo;r.motion(mi).g4_outer_upper_Nm=hi;end;"+needle)
fresh=fresh.replace("'source_manifest','evidence/monitor_frozen.json'", "'source_manifest','evidence/outer_interval_source_freeze.json'")
fresh=fresh.replace("'total',56", "'total',40").replace("assert(count==56)","assert(count==40)").replace('ALL56_TRAJECTORIES_COMMITTED','ALL40_TRAJECTORIES_COMMITTED').replace('gmonver.run_windows','gbounds.run_windows')
(root/'src/+gbounds/run_fresh.m').write_text(fresh,encoding='utf-8')
windows=(root/'src/+gmonver/run_windows.m').read_text(encoding='utf-8').replace('results/fresh_monitor_versioned','results/fresh_outer_interval').replace('evidence/versioned_windows_progress','evidence/outer_interval_windows_progress').replace('numel(files)==56','numel(files)==40').replace('for i=1:56','for i=1:40').replace('/56','/40')
(root/'src/+gbounds/run_windows.m').write_text(windows,encoding='utf-8')
entry=(root/'tools/versioned_producer_entry.m').read_text(encoding='utf-8').replace('gmonver.run_fresh','gbounds.run_fresh').replace('versioned_numerical_done','outer_interval_numerical_done').replace("'tasks',56","'tasks',40").replace('versioned_exit_authorized','outer_interval_exit_authorized').replace('versioned_parent_failure','outer_interval_parent_failure').replace('VERSIONED_PRODUCER','OUTER_INTERVAL_PRODUCER')
(root/'tools/outer_interval_entry.m').write_text(entry,encoding='utf-8')
print(json.dumps(protocol,indent=2))
