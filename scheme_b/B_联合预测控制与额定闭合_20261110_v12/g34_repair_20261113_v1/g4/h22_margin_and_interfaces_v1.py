"""Quantify the design margins of the validated one-point witness, without promoting it."""
from pathlib import Path
import math
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import ROOT,guard,read,utc
from h22_initial_protocol_v1 import H,OMEGA
from g4_native_queue_runner_v3 import check_sources,source,write_new


def main():
    guard()
    raw=H/'h22_rated_1160_q102_20261119i_h22_hot_m1_coarse_rated_readback.json'
    temp=H/'h22_q102_hot_numerical_thermal_transient_20261119p.json'
    fundamental=H/'h22_q102_hot_terminal_fundamental_20261119q.json'
    plan=H/'h22_target_and_admission.json'
    a,b,c,t=(read(p) for p in (raw,temp,fundamental,plan))
    assert b['native_hot_point']==c['witness']==source(raw)
    assert a['conditional_22kW_point_on_charged_shaft_screen'] and b['temperature_115C_hypothesis_screen_pass']
    p=a['test_conditions'];case=a['case'];expect=t['rated_output_W']
    u=t['high_power_variant']
    limit=u['minimum_DC_for_this_design_screen_V']*u['usable_modulation_fraction_of_Vdc_over_sqrt3']/math.sqrt(3)
    ip=math.hypot(case['id_A'],case['iq_A'])
    l=(limit-p['terminal_base_peak_V'])/(3*OMEGA*ip)
    assert l>=u['assumed_unmodelled_phase_end_leakage_H_max']
    cooling=b['steady_cooling_options'][-1]
    model=cooling['thermal_boundary']
    assert model['name']=='jacket_with_potted_endcaps_B'
    row=cooling['mechanical_placement_cases'][0]['fine']
    P=row['all_modeled_motor_loss_W']
    # All steady heat exits one sink in this model. Raising or lowering sink
    # T shifts every node equally for fixed losses. T_excess_internal is invariant
    # to that one outlet conductance; it is a finite model result, not CFD.
    delta_internal=cooling['worst_hotspot_C']-model['boundary_C']-P/model['g_jacket']
    G_min=P/(115.-model['boundary_C']-delta_internal)
    motor=case['samples']['native_moving_torque_Nm']
    gear_path=ROOT.parent/'机械齿形与装配设计_20261119_v1/gear_design_numeric.json'
    gear=read(gear_path)['mechanical_screen'];n=gear['total_ratio']
    assert n==600
    write_new(H/'h22_hot_rated_voltage_cooling_mechanical_margin_20261119r.json',dict(
        schema='B_H22_ONE_NATIVE_HOT_POINT_MARGIN_DIAGNOSTIC_V1',utc=utc(),source_files=[source(p0) for p0 in (raw,temp,fundamental,plan,gear_path)],
        rated_target_Nm_at_1160=expect/OMEGA,
        mechanical_power_margin_W=p['conservative_conditional_shaft_W']-expect,
        minimum_bus_margin_V=u['minimum_DC_for_this_design_screen_V']-p['required_minimum_DC_for_declared_fraction_V'],
        allowable_effective_external_phase_leakage_upper_mH_for_voltage_gate=1000*l,
        declared_unmeasured_external_phase_leakage_mH=u['assumed_unmodelled_phase_end_leakage_H_max']*1000,
        phase_winding_current_density_A_mm2=c['conditional_conductor_current_density_A_mm2'],
        total_conservative_upper_motor_heat_W=P,Jacket_model_bound_to_coolant_W_K=model['g_jacket'],
        steady_hotspot_minimum_model_Gjacket_for_115C_W_K=G_min,
        ideal_water_rise_C_for_8_LPM=P/(992.*4180.*8/60000),
        thermal_restart_amendments_required_for_hardware=True,
        sampled_native_torque_range_Nm=[motor['minimum'],motor['maximum']],
        mean_rotor_moving_torque_Nm=motor['mean'],
        scaled_peak_ideal_rigid_branch_for_screening_only_Nm=n*motor['maximum'],
        prior_pinion_ring_branch_preliminary_limit_Nm=gear['default_branch_limit_for_gear_sizing_Nm'],
        instantaneous_gear_load_requires_joint_mechanical_model=True,
        alternate_low_voltage_winding_equivalence=dict(
          proposed_parallel_paths=2,series_turns_each=18,
          preserves_ampere_turns_and_copper_only_if_same_winding_branches_confirmed=True,
          needed_total_phase_peak_A_if_ideal_same_ampere_turns=2*ip,
          minimum_DC_equivalence_V_if_ideal=p['required_minimum_DC_for_declared_fraction_V']/2,
          not_a_frozen_replacement_design=True),
        physical_loss_temperature_or_gear_evidence=False,
        full_native_cold_mesh_and_continuous_rating_pass=False,real_continuous_rating_pass=False,G4_pass=False))
    print('H22_ONE_POINT_DESIGN_MARGINS',G_min,1000*l,n*motor['maximum'],flush=True)
    guard()


if __name__=='__main__':
    main()
