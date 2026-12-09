from pathlib import Path
import json,hashlib,csv,shutil
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261108_v2'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert not (OLD/'results/validation').exists(),'Prior validation must not have been observed'
old=json.loads((OLD/'config/split_registry.json').read_text(encoding='utf-8'))
rows=[];references=[]
for r in old['rows']:
    if r['split']=='development':
        stage='blade_support_pilot' if r['index'] in [1,2,3,4,7,11,19,31] else 'blade_support_full'
    elif r['split']=='calibration':stage='calibration'
    else:continue
    path=OLD/'results'/stage/(r['case_id']+'__window_cost.mat');receipt=path.with_suffix('.DONE.json')
    d=json.loads(receipt.read_text(encoding='utf-8-sig'));assert sha(path)==d['sha256']
    references.append(dict(case_id=r['case_id'],source_mat=str(path),sha256=d['sha256'],original_role=r['split'],role_in_new_revision='observed_development_only',original_index=r['index']))
    rows.append(dict(r,split='development',index=len(rows)+1,reference_mat=str(path),original_role=r['split']))
for r in old['rows']:
    if r['split'] in ['validation','stress']:rows.append(r)
base=3382200
for i in range(1,25):rows.append(dict(split='calibration',index=i,case_id=f'K{i:03}',scenario_class=(i-1)%4+1,base=base,plant_seed=base+i,noise_seed=base*1000+i))
allseeds=[r[k] for r in rows for k in ['plant_seed','noise_seed']]
assert len(allseeds)==len(set(allseeds)) and max(allseeds)<2**32
registry=dict(status='ROLES_REGISTERED_BEFORE_NEW_TERMINAL_RESULTS',rows=rows,old_calibration_role_change='C001-C024 remain calibration for v2, but are observed diagnostics/development for this new version. New K001-K024 seeds are disjoint. V001-V080 remain never-executed.')
(ROOT/'config/split_registry.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'config/development_references.json').write_text(json.dumps(references,ensure_ascii=False,indent=2),encoding='utf-8')
p=json.loads((OLD/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
for key in ['behavioral_parameters_frozen','selected_from_development_only','outer_latency_p99_ms','outer_latency_max_ms','original_outer_latency_target_met']:p.pop(key,None)
p.update(version='G1_terminal_recovery_revision_v3_development',selected_variant='blade_terminal',validation_status='LOCKED',terminal_omega_rad_s=3.,terminal_excess_rate_gain_s_inv=4.,terminal_angle_band_deg=.25,terminal_exit_multiplier=2.,terminal_blend_ramp_s=.02,terminal_ref_speed_tolerance_rad_s=1e-9,terminal_support_consistency_fraction=.05,revision_reason='v2 C011 has 53.3ms additional reverse duration caused by post-unload endpoint overshoot/correction. Add a bounded raw-task terminal recovery controller after observed high-load history; do not slow velocity merely below the reversal reporting threshold.',terminal_scope='Only after high-load history, current low/settled support estimate, completed reference ramp and approach within0.25deg. Original reference, plant, voltage/current/slew and raw acceptance unchanged.',fresh_calibration_tasks=24,observed_development_tasks=56,independent_validation_tasks=80,pilot_cases=['D001','D003','D007','D019','D023','D031','C003','C011','C019','C023'],all_previous_results_retained=True,old_calibration_not_transferred=True,primary_gate_unchanged=True)
(ROOT/'config/protocol_terminal.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
refdir=ROOT/'results/development_reference';refdir.mkdir()
summary=[]
for r in references:
    path=Path(r['source_mat']);shutil.copy2(path,refdir/path.name);shutil.copy2(path.with_suffix('.DONE.json'),refdir/path.with_suffix('.DONE.json').name)
    assert sha(refdir/path.name)==r['sha256']
    table=list(csv.DictReader((path.parent/'summary.csv').open(encoding='utf-8-sig')))
    summary.append(next(x for x in table if x['case_id']==r['case_id'] and x['variant']=='window_cost'))
with (refdir/'summary.csv').open('w',newline='',encoding='utf-8') as f:
    wr=csv.DictWriter(f,fieldnames=list(summary[0]));wr.writeheader();wr.writerows([{k:r.get(k,'') for k in summary[0]} for r in summary])
print(json.dumps(dict(status='NEW_TERMINAL_REVISION_INITIALIZED',observed_development_tasks=56,new_calibration_tasks=24,untouched_validation_tasks=80)))
