from g2_common import *
import math,numpy as np
c=read(D2/'motor_definition_v2_AH.json');d=read(D2/'geometric_export_AH.json');axis=np.asarray(read(D2/'frozen_dq_axis_AH.json')['axis_d'])
I=80.;a=-I*axis[1];b=I*axis[0];hold=np.array([a,-.5*a+math.sqrt(3)/2*b,-.5*a-math.sqrt(3)/2*b]);assert abs(np.sum(hold**2)-1.5*I**2)<1e-9
R=d['Rs_phase_20C_ohm'];factor=1+.00393*100
write(D2/'electrical_unit_contract.json',dict(utc=utc(),design_id=c['design_id'],
    Park_transform='amplitude invariant,2/3Clarke; dqcurrent norm equals balanced sinusoidal phase peak',
    current_limit_dq_A=80,rotating_phase_peak_A=80,rotating_phase_RMS_A=80/math.sqrt(2),connection='star',parallel_paths=1,
    DC_bus_V=200,maximum_phase_voltage_vector_peak_V=200/math.sqrt(3),line_voltage_fundamental_RMS_from_phase_peak_factor=math.sqrt(1.5),
    mechanical_speed_rpm=200,mechanical_speed_rad_s=200*math.pi/30,pole_pairs=3,electrical_frequency_Hz=10,
    phase_series_turns=d['phase_series_turns'],physical_turns_per_coil=3,sector_half_side_equivalent_turns=1.5,sector_multiplier=6,
    physical_wire_area_mm2=d['wire_area_m2']*1e6,phase_wire_length_m=d['phase_wire_length_m'],
    phase_R20_ohm=R,phase_R120_ohm=R*factor,copper_temperature_coefficient_per_K=.00393,
    homogeneous_stranded_region_conductivity='bulkCuConductivity(T)*0.5fill; not bulk conductivity over the entire coil-side region',
    copper_loss_rotating80A_20C_W=1.5*I*I*R,copper_loss_rotating80A_120C_W=1.5*I*I*R*factor,
    holding_Id0_Iq80_phase_DC_and_RMS_A=hold.tolist(),holding_phase_copper_20C_W=(hold**2*R).tolist(),
    holding_total_copper20C_W=float(np.sum(hold**2)*R),
    holding_thermal_note='At standstill the actual phase currents are DC and phase-specific; do not assign56.5685A RMS to every phase or reuse balanced rotating heat distribution',
    end_turn_length_per_turn_m=c['winding']['end_turn_extra_length_per_turn_m'],end_turn_inductance_H_assumed=0,
    legacy_not_calibration_targets=dict(current128p29A='Original peak/RMS/branch meaning unresolved; not used',copper790p919W='Not forced to match a different geometry/current/temperature',backemf136p189='Original speed/line/phase/peak/RMS source unresolved; not forced'),
    G1_Mf_parameter_backfill=False,real_inverter_PWM_DC_regeneration_or_protection_validated=False))
progress('ELECTRICAL_UNITS_AND_HOLDING_PHASE_HEAT_FROZEN',R20_ohm=R,holding_phase_A=hold.tolist())
