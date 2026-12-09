"""Create immutable input registers before numerical experiments."""
from pathlib import Path
import hashlib,json,datetime
ROOT=Path(__file__).resolve().parents[1]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def write(name,data):
    p=ROOT/name
    if p.exists(): raise FileExistsError(p)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
source=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sorted((ROOT/'source_g0').rglob('*')) if p.is_file()]
write('evidence/starting_source_hashes.json',source)
# Old study's known bases are 336/337xxxx; enumerate every archived sample manifest too.
old_seeds=set()
import csv
for p in ROOT.parent.rglob('*sample_manifest.csv'):
    if ROOT in p.parents: continue
    for row in csv.DictReader(p.open(encoding='utf-8-sig')):
        for k,v in row.items():
            if k and 'seed' in k.lower() and v:
                try: old_seeds.add(int(float(v)))
                except ValueError: pass
registry=[]
for split,n,base in [('development',32,3381100),('calibration',24,3381200),('validation',80,3381300),('stress',16,3381400)]:
    for i in range(1,n+1):
        registry.append(dict(split=split,index=i,case_id=f'{split[0].upper()}{i:03}',scenario_class=(i-1)%4+1,base=base,plant_seed=base+i,noise_seed=base*1000+i))
all_seeds=[x[k] for x in registry for k in ['plant_seed','noise_seed']]
assert len(all_seeds)==len(set(all_seeds)) and max(all_seeds)<2**32
assert not set(all_seeds)&old_seeds
write('config/split_registry.json',dict(status='REGISTERED_BEFORE_NEW_RESULTS',old_seed_values_checked=len(old_seeds),rows=registry,validation_access='DO_NOT_EXECUTE_BEFORE_ALGORITHM_AND_CALIBRATION_FREEZE',old_336_337_series_excluded=True))
write('config/control_protocol.json',dict(version='B_remaining_repair_v1',date_jst='2026-11-08',scope='Hypothetical original M_f model; new conditional design is a separate track',nodes_s=[.001,.005,.01,.02,.03],limit_Nm=80000,development_rounds_max=2,development_cases=32,first_batch_cases=[1,2,3,4],variants=['window_cost','fixed_total_minimax','task_first_minimax'],first_round_variants=['window_cost','fixed_total_minimax'],controller_information=['measured motor angles/speeds/dq currents/blade angle and speed','received current-reference capacity report','nominal parameters','raw current reference'],forbidden=['true plant parameters','future load/capacity events','true branch torque','future baseline commands'],minimax=dict(secondary_headroom_Nm=20,output_nominal_guard_only=True,predictor='existing nominal 11-state finite current-bandwidth model',total_policy='same-state baseline total preserved exactly',solver='linprog epigraph then existing convex polygon quadratic tie-break'),new_validation_allowed=False,protection_track='separate explicitly changed-plant scenario, never compared to unprotected baseline as controller gain',old_gates_unchanged=True))
write('config/conditional_motor.json',dict(design_id='H36P6_V140_20261108_v1',evidence='HYPOTHETICAL_NEW_REFERENCE_NOT_SENIOR_ORIGINAL_MACHINE',route='R_ref_and_R_task_kept_separate',units=dict(length='mm',current='phase peak A = dq amplitude for balanced sinusoidal source',voltage='phase peak V unless explicitly suffixed',resistance='phase ohm at 20 C',turns='series turns per coil, single parallel path'),geometry=dict(stator_outer_radius_mm=155,stator_bore_radius_mm=105,rotor_outer_radius_mm=104,rotor_shaft_radius_mm=37.5,stack_length_mm=180,slots=36,poles=6,slot_inner_radius_mm=107,slot_outer_radius_mm=137,slot_width_mm=7.0,slot_opening_width_mm=3.0,slot_opening_outer_radius_mm=108,magnet_length_mm=42,magnet_thickness_mm=5.5,magnet_pair_tilt_deg=20,magnet_inner_joint_radius_mm=76,bridge_minimum_mm=1.5),winding=dict(layers=2,coil_pitch_slots=5,turns_per_coil=3,parallel_paths=1,connection='star',strands_parallel_per_turn=1,fill_factor_assumed=.40,end_turn_extra_length_per_turn_m=.35),materials=dict(steel=dict(name='HYP_linear_steel_mu1000',relative_permeability=1000,density_kg_m3=7650,nonlinear_BH_available=False),magnet=dict(name='HYP_PM_Br1p22_mu1p05',Br_T=1.22,relative_permeability=1.05,density_kg_m3=7500,temperature_curve_available=False),copper=dict(conductivity_S_m=58000000,density_kg_m3=8960,alpha_R_per_K=.00393)),field=dict(solution='Magnetostatic',rotor_angle_deg=0,current_phase_peak_A=80,load_angle_electrical_deg=90,mesh_max_lengths_mm=[5,3,2],max_passes=8,relative_energy_error_percent=1),unknowns=['original slot and magnet geometry','original turns and parallel connection','real steel B-H and loss coefficients','PM temperature and demagnetization curves','real cooling and duty','real electrical/mechanical/thermal ratings'],prohibited_claims=['replication of senior motor','nonlinear saturation/demagnetization validation','real 22 kW rating','G2 complete from one solve']))
write('config/conditional_thermal.json',dict(version='conditional_LPTN_v1',evidence='HYPOTHETICAL_NO_MEASURED_CALIBRATION',design_id='H36P6_V140_20261108_v1',nodes=['winding','stator','rotor_magnet','housing'],ambient_C=40,initial_C=[40,40,40,40],thermal_capacitance_J_K=[3500,21000,14000,12000],conductance_edges_W_K=[[0,1,18],[1,2,4],[1,3,35],[2,3,3]],ambient_conductance_W_K=[0,0,0,12],resistance_source='geometric conditional winding calculation at 20 C',R_temperature_reference_C=20,alpha_R_per_K=.00393,other_losses_W=[0,80,12,10],conditional_winding_limit_C=120,temperature_limit_evidence='NAMED_ASSUMPTION_NOT_INSULATION_RATING',duty=dict(period_s=60,on_s=10,on_phase_peak_A=80,off_phase_peak_A=0,cycles=120),continuous_phase_peak_A=[20,40,60,80],cooling_multipliers=[.5,1,2],missing=['measured thermal calibration and holdout','verified real duty and cooling','FEA or measured iron/PM/mechanical losses','documented material temperature limits'],G3_real_rating_complete=False))
write('evidence/input_register_receipt.json',dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_files=len(source),new_tasks=len(registry),independent_seed_check=True,user_material_answer='暂无，先完成条件性仿真模型',original_G0_untouched=True))
print(json.dumps(dict(source_files=len(source),registered_tasks=len(registry),old_seeds_checked=len(old_seeds))))
