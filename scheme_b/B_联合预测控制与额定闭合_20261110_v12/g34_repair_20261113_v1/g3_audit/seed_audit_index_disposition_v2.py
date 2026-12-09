"""Append an index-semantics disposition without rerunning the seed scanner.

Keep the original24 raw-index warnings and original exit1 receipt immutable.
New seed collision/range/recipe gates are separate from historical consistency.
"""
from pathlib import Path
import os,sys,json,hashlib,datetime,copy
sys.dont_write_bytecode=True
D34=Path(__file__).resolve().parents[1]
ROOT=D34.parent
BASE=ROOT.parent
R34=ROOT/'reports/g34_repair_20261113_v1'
OLD=R34/'g4_seed_registry_audit_v1.json'
OUT=R34/'g4_seed_registry_audit_v2.json'
assert not OUT.exists(), 'Refuse overwrite'
assert Path(os.environ['TEMP']).is_relative_to(Path('E:/B_G34_20261113_v1'))

def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for part in iter(lambda:f.read(1048576),b''):h.update(part)
 return h.hexdigest()

v1=read(OLD)
changed=[x['path'] for x in v1['json_sources']+v1['source_evidence'] if sha(x['path'])!=x['sha256']]
old_registry=BASE/'G1_控制性能修复_20261108_v2/config/split_registry.json'
new_registry=BASE/'G1_控制性能修复_20261109_v3/config/split_registry.json'
old_data,new_data=read(old_registry),read(new_registry)
original_rows={x['case_id']:x for x in old_data['rows']}
new_rows={x['case_id']:x for x in new_data['rows']}
dispositions=[]
unresolved=[]
for item in v1['generator_rule']['pair_failures']:
 source=Path(item['source'])
 parts=item['pointer'].strip('/').split('/')
 row=new_data
 for part in parts:row=row[int(part)] if isinstance(row,list) else row[part]
 original=original_rows.get(row.get('case_id'),{})
 supported=(source==new_registry and row.get('original_role')=='calibration'
     and row.get('split')=='development'
     and all(original.get(k)==row.get(k) for k in ['base','plant_seed','noise_seed','case_id'])
     and original.get('split')=='calibration'
     and isinstance(original.get('index'),int)
     and row['index']==original['index']+32
     and row['plant_seed']==row['base']+original['index']
     and row['noise_seed']==row['base']*1000+original['index'])
 disposition=dict(case_id=row.get('case_id'),source=item['source'],pointer=item['pointer'],
     displayed_development_index=row.get('index'),original_generator_index=original.get('index'),
     base=row.get('base'),plant_seed=row.get('plant_seed'),noise_seed=row.get('noise_seed'),
     original_role=row.get('original_role'),current_role=row.get('split'),
     original_registry=str(old_registry),original_registry_sha256=sha(old_registry),
     current_registry_sha256=sha(new_registry),original_pair_and_32_offset_supported_by_both_registries=supported,
     disposition='Retain as historical raw-index consistency warning. Occupancy uses actual plant/noise integers; no old registry is corrected or reclassified as internally uniform.')
 dispositions.append(disposition)
 if not supported:unresolved.append(disposition)

gates=dict(
 new_candidate_ranges_no_actual_seed_collision=all(not x['exact_prior_seed_intersection'] and not x['earlier_new_group_intersection'] for x in v1['allocations']),
 new_candidate_ranges_no_conservative_reserved_block_collision=all(not x['conservative_old_base_1_to999_block_intersections'] for x in v1['allocations']),
 new_candidate_ranges_uint32=all(x['all_plant_and_noise_in_uint32_range'] for x in v1['allocations']),
 source_generator_recipe=v1['generator_rule']['verified_in_export_source'] and v1['generator_rule']['verified_uint32_assert_in_sample_source'],
 retained_sources_parsed_and_stable=not v1['existing_inventory']['parse_failures'] and not changed,
 prior_actual_pairs_uint32=not v1['generator_rule']['recorded_pair_uint32_violations'])
ready=all(gates.values())
result=copy.deepcopy(v1)
result['material_passport']['version_label']='g4_seed_registry_audit_v2'
result['utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
result['status']='SEED_IDENTIFIERS_RESERVED_WITH_HISTORICAL_INDEX_WARNING' if ready else 'NEW_SEED_REGISTRATION_GATE_NOT_PASSED'
result.pop('all_collision_and_source_checks_pass',None)
result['new_seed_registration_gates']=gates
result['new_seed_registration_pass']=ready
result['historical_registry_internal_index_consistency']=False if dispositions else True
result['historical_raw_index_anomalies_retained']=v1['generator_rule']['pair_failures']
result['historical_index_semantics_dispositions']=dispositions
result['historical_index_semantics_explanation_supported']=not unresolved
result['unresolved_historical_explanation_items']=unresolved
result['historical_role_change_source']=dict(path=str(new_registry),sha256=sha(new_registry),
    field='/old_calibration_role_change',text=new_data['old_calibration_role_change'])
result['generator_rule']['raw_index_recipe_warnings_count']=len(dispositions)
result['generator_rule']['historical_index_warning_blocks_new_disjoint_identifiers']=False
result['source_input_changes_during_disposition']=changed
result['prior_audit']=dict(path=str(OLD),sha256=sha(OLD),status=v1['status'],original_exit_code=1,
    original_source_script=str(D34/'g3_audit/seed_audit_registry_v1.py'),
    preserved=True,reason_for_prior_warning='v1 treated each registry index as a generator index, exposing24 old merged-development rows with indices33..56 but original calibration seeds1..24')
for source in result['json_sources']:
 source['selected_seed_fields_present']=bool(source['plant_seed_count'] or source['noise_seed_count'] or source['declared_or_conservatively_excluded_bases'] or source['untyped_seed_references'] or source['planned_reservations'])
result['execution_scope'].update(script=str(Path(__file__).resolve()),script_sha256=sha(__file__),
    prior_scanner_rerun=False,new_profiles_generated=False,old_sources_or_results_modified=False)
result['fairness_boundaries'].append('Historical raw-index consistency remains false/warning. The supported role-change explanation does not rewrite that gate, and actual old plant/noise pairs remain occupied.')
OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps(dict(status=result['status'],new_seed_registration_pass=ready,
    gates=gates,historical_index_consistency=False,historical_warning_rows=len(dispositions),
    explanation_supported=not unresolved,report=str(OUT)),ensure_ascii=False),flush=True)
if not ready:raise SystemExit('New identifier gate failed; output retained')
