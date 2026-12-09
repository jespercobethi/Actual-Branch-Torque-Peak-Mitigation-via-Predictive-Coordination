"""Dimensioned cooling and load interface for the H22 candidate. No hardware release."""
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import ROOT, guard, read, utc
from h22_initial_protocol_v1 import H, OMEGA
from h22_rotational_rating_stage_v1 import PLAN
from g4_native_queue_runner_v3 import source, check_sources, write_new


def main():
    guard()
    model=read(PLAN);check_sources([model['h22_target']])
    pf=H/'h22_continuous_thermal_preflight_20261119e.json'
    res=read(pf);check_sources(res['source_files'])
    assumptions=next(x for x in res['tests'] if x['thermal_boundary']['name']=='jacket_with_potted_endcaps_B')
    prototype=next(x['fine'] for x in assumptions['mechanical_placement_cases'] if x['fine']['mechanical_source_deposited_at']=='rotor')
    t=read(model['h22_target']['path'])
    cfg=read(t['high_power_variant']['fixed_radial_geometry_V20_config_source']['path'])
    c=next(x for x in cfg['motors'] if x['tilt_deg']==20)
    motor=c['config']['geometry'];assembled=c['derived']
    gear_file=ROOT.parent/'机械齿形与装配设计_20261119_v1/gear_design_numeric.json'
    gear=read(gear_file)
    assert gear['geometric_pre_design_pass'] and not gear['iso6336_fatigue_pass']
    # A six-turn rectangular helical channel. Input water constants are rounded near
    # 40 C; the chosen derating is a design scenario, not a proved lower bound.
    rho,mu,water_k,cp=992.,.000653,.630,4180.
    al_k=.160e3
    r0=motor['stator_outer_radius_mm']/1000
    z=motor['stack_length_mm']/1000
    width,depth,base,sleeve,pitch=.012,.006,.003,.003,.024
    loops=6
    rc=r0+base+depth/2
    OD=2*(r0+base+depth+sleeve)
    assert OD*1000<=gear['assembly']['motor_max_installed_body_diameter_mm']
    assert loops*pitch<=z
    channel_A=width*depth
    dh=2*width*depth/(width+depth)
    length=math.hypot(2*math.pi*rc,pitch)*loops
    area=width*length   # wetted channel floor only
    flow=8./(1000*60)
    v=flow/channel_A
    Re=rho*v*dh/mu;Pr=mu*cp/water_k
    assert 10000<Re<5e6 and .6<Pr<2000
    darcy=(.79*math.log(Re)-1.64)**-2
    Nu=darcy/8*(Re-1000)*Pr/(1+12.7*math.sqrt(darcy/8)*(Pr**(2/3)-1))
    hc=Nu*water_k/dh
    dP=(darcy*length/dh+6)*rho*v*v/2
    simple_UA=1/(1/(.25*hc*area)+base/(al_k*area))
    assert simple_UA>100
    source_heat=prototype['all_modeled_motor_loss_W']
    delta=source_heat/(rho*cp*flow)
    fluid_heat_at_5K_W=5*rho*flow*cp
    copper=prototype['copper_at_120_plus_allowances_W']
    assert delta<5.
    stator_contact_area=2*math.pi*r0*z
    g_end=24*3*2*(.0066+.012)*.175*120
    # Preliminary centrifugal force budget: count the entire rotor and PM mass
    # of a 60-degree pole at the maximum radius, not a local bridge stress field.
    mass=(assembled['rotor_steel_mass_kg']+assembled['magnet_mass_kg'])/6
    rad=motor['rotor_outer_radius_mm']/1000
    f=mass*rad*OMEGA**2
    req=22000/OMEGA
    ratio=gear['mechanical_screen']['reducer_ratio']
    all_r=gear['mechanical_screen']['total_ratio']
    shaft_voltage_cap=t['high_power_variant']['minimum_DC_for_this_design_screen_V']
    write_new(H/'h22_interface_preliminary_20261119f.json',dict(
        schema='B_H22_DIMENSIONAL_AND_LOAD_INTERFACE_SCREEN_V1',utc=utc(),
        sources=[source(p) for p in (PLAN,pf,gear_file,Path(__file__))],
        frozen_h22_candidate_dq_A=model['selected_current_dq_A'],
        planned_cooling=dict(
            body_base_stator_diameter_mm=2*r0*1000,jacket_body_outside_diameter_mm=OD*1000,
            motor_body_diameter_limit_mm=gear['assembly']['motor_max_installed_body_diameter_mm'],
            available_radial_margin_mm=(gear['assembly']['motor_max_installed_body_diameter_mm']-OD*1000)/2,
            active_axial_length_mm=1000*z,flow_path='six-turn single helix, axial-end feed and return, ports not included in fit',
            rectangular_section_W_H_mm=[width*1000,depth*1000],helix_pitch_mm=pitch*1000,
            total_single_path_length_m=length,wall_to_stator_mm=1000*base,outer_sleeve_mm=1000*sleeve,
            water_flow_each_L_min=8.,parallel_supply_three_total_L_min=24.,estimated_mean_fluid_velocity_m_s=v,
            design_stressor_water_delta_C=delta,inlet_assumed_C=40.,worst_coolant_reference_C=45.,
            water_energy_budget_at_5K_rise_W=fluid_heat_at_5K_W,Re=Re,Pr=Pr,Nu=Nu,
            ideal_channel_h_W_m2K=hc,derating_for_UA_not_validated=.25,
            flow_drop_estimate_kPa=dP/1000,channel_UA_with_derating_W_K=simple_UA,thermal_model_UA_needed_W_K=100.,
            required_mean_stator_housing_conductance_W_m2K=65/stator_contact_area,
            end_turns_to_cooled_endcap_effective_boundary_W_K=g_end,
            potting_geometry_and_hydraulic_rating_measured=False,unverified_corrosion_protection_and_pressure_require_new_design=True,
            formula_sources=['https://doi.org/10.1016/j.ijheatmasstransfer.2013.04.015','https://webbook.nist.gov/chemistry/fluid/']),
        geometry_and_rotor_load=dict(full_60deg_sector_mass_upper_kg=mass,max_radius_m=rad,
            centrifugal_force_per_pole_upper_N_at_1160=f,internal_test_overspeed_multiplier_not_a_standard_claim=1.2,
            upper_N_at_1392=1.2**2*f,
            ratio_of_centrifugal_load_1160_to_200=(1160/200)**2,
            mean_counting_only_entire_pole_on_single_min_bridge_N_mm2=f/(motor['bridge_minimum_mm']*motor['stack_length_mm']),
            local_stress_fatigue_and_overspeed_accepted=False),
        gear_at_nameplate=dict(ratio=all_r,blade_speed_if_rated_motor_reaches_1160_deg_s=1160/all_r*6,
            one_pinion_torque_ideal_Nm=req*ratio,one_ring_branch_input_torque_ideal_Nm=req*all_r,
            mechanical_screen_previous_branch_max_Nm=gear['mechanical_screen']['default_branch_limit_for_gear_sizing_Nm'],
            G4_existing_blade_speed_and_commands_unchanged=True),
        electrical_interface_screen=dict(rough_minimum_dc_current_excluding_inverter_A_per_motor=(22000+source_heat)/shaft_voltage_cap,
             voltage_resources_compared_at_400Vdc_vs_previous_200Vdc=True,
             branch_thermal_planning_loss_W=source_heat,conditional_thermal_copper_P120_with_multipliers_W=copper,
             full_nameplate_three_motor_kW=66,hardware_current_or_voltage_supply_measured=False),
        conditional_geometry_only=True,real_continuous_rating_pass=False,G4_pass=False))
    print('H22_INTERFACE_SCREEN',f,delta,dP/1000,simple_UA,OD*1000,flush=True)
    guard()


if __name__=='__main__':
    main()
