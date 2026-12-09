from pathlib import Path
import json,hashlib,sys,numpy as np
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'后续修复_控制电磁与热验证_20261108_v1'
sys.path.insert(0,str(OLD/'em'));from motor_geometry import derive,build_geometry
c=json.loads((OLD/'config/conditional_motor_library_v2.json').read_text(encoding='utf-8'));d=derive(c,build_geometry(c));q=json.loads((ROOT/'em/dq_map_receipt.json').read_text(encoding='utf-8'));pre=json.loads((ROOT/'em/excitation_preflight_receipt.json').read_text(encoding='utf-8'))
assert q['status']=='CONDITIONAL_NONLINEAR_DQ_MAP_AND_LOCAL_INCREMENTAL_MATRIX_SOLVED' and pre['status'].startswith('PASS_ACTUAL_')
grid=[];psi=q['axes']['psi_Wb']
for p in q['points']:
    if p['id_A'] not in [-40,0,40] or p['iq_A'] not in [0,40,80]:continue
    grid.append(dict(id_phase_peak_A=p['id_A'],iq_phase_peak_A=p['iq_A'],lambda_d_Wb=p['lambda_d_Wb'],lambda_q_Wb=p['lambda_q_Wb'],instantaneous_torque_Nm=p['torque_Nm'],
        apparent_Ld_PM_subtracted_H=(p['lambda_d_Wb']-psi)/p['id_A'] if p['id_A'] else None,apparent_Lq_H=p['lambda_q_Wb']/p['iq_A'] if p['iq_A'] else None))
assert len(grid)==9
output=dict(design_id='B4_CONDITIONAL_GROUPED_DQ_GRID_THETA0',parent_design_id=c['design_id'],evidence='CONDITIONAL_GEOMETRY_AND_INSTALLED_LIBRARY_NONLINEAR_FEA_NOT_REAL_MACHINE_IDENTIFICATION',
    units=dict(current='phase peakA=dq amplitude for balanced sinusoidal excitation',resistance='complete phaseohm at20C including assumed endturns',flux='Wb',incremental_inductance='H',rotor_angle='mechanicaldeg'),
    geometry_and_winding=c['geometry']|dict(turns_per_coil=3,phase_series_turns=d['phase_series_turns'],parallel_paths=1,connection='star'),
    Rs_phase_20C_ohm=d['Rs_phase_20C_ohm'],rotor_inertia_kg_m2=d['rotor_inertia_kg_m2'],copper_mass_kg=d['copper_mass_kg'],stator_steel_mass_kg=d['stator_steel_mass_kg'],rotor_steel_mass_kg=d['rotor_steel_mass_kg'],magnet_mass_kg=d['magnet_mass_kg'],
    local_no_load_Clarke_flux_norm_Wb=psi,local_d_axis=q['axes']['d'],local_q_axis=q['axes']['q'],rotor_angle_mechanical_deg=0,
    grid=grid,incremental_matrix_at_id0_iq80A_H=q['incremental_dq_H']['1'],incremental_central_difference_steps_A=[2,1],
    finite_difference_step_relative_change=q['finite_difference_step_relative_change'],cross_reciprocity_relative_residual=q['cross_reciprocity_relative_residual'],positive_definite=q['local_matrix_positive_definite'],
    transient_excitation_preflight_actual_current_error_A=max(x['maximum_difference_A'] for x in pre['phase_current_checks'].values()),
    independently_computed_geometric_active_R_matches_field_relative=pre['active_R_relative_difference'],
    source_library_BH_temperature_verified=False,magnet_demagnetization_temperature_curve_verified=False,
    eligible_for_automatic_original_Mf_parameter_replacement=False,
    replacement_rejection_reasons=['OriginalMf physical geometry was never identified','A coupled local differential matrix cannot be substituted as two global constantLd/Lq values','Full operating angle/current/speed/temperature/loss envelope is incomplete','G4fair four-combination control/design evaluation has not run'],
    original_control_parameters_changed=False,complete_physical_G2_or_G3_acceptance=False,
    source_hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['em/dq_map_receipt.json','em/excitation_preflight_receipt.json']})
(ROOT/'em/conditional_grouped_dq_export.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:output[k] for k in ['design_id','Rs_phase_20C_ohm','rotor_inertia_kg_m2','copper_mass_kg','incremental_matrix_at_id0_iq80A_H','eligible_for_automatic_original_Mf_parameter_replacement']},indent=2))
