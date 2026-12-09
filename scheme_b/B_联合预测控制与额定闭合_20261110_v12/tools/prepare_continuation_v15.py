from common import *
source=(ROOT/'tools/run_holding_extension.py').read_text(encoding='utf-8')
for old,new in [('joint_holding_pilot_decisions','joint_force_pilot_decisions'),('holding','force'),('HOLDING','FORCE'),('joint_binary','force_binary'),('force_build.json','shaft_force_build.json'),('force_source_freeze.json','shaft_force_source_freeze.json')]:
 source=source.replace(old,new)
target=ROOT/'tools/run_force_extension.py';assert not target.exists();target.write_text(source,encoding='utf-8')
write(ROOT/'config/selected_rating_basis_20261111.json',dict(utc=utc(),user_selected=True,phase_peak_current_A=80,speed_rpm=200,DC_bus_V=200,rating_scope='conditional geometry-specific design-level simulation acceptance',nominal_power_kW='approximately2.5, determine from solved mean torque',real_machine_experimental_acceptance=False,original_control_Mf_unchanged=True,other_assumed_conditions_must_be_explicit=True))
print('CONTINUATION_PREPARED',flush=True)
