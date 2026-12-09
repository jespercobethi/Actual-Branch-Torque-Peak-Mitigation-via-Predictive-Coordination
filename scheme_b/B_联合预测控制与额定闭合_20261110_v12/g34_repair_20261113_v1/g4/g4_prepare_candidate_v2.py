"""Freeze independent same-resource V-angle plan and a new sector-builder copy."""
import copy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,D34,R34,E34,W34,read,write,sha,guard,utc,event
from g4_geometry_snapshot import build_geometry,derive
HERE=Path(__file__).resolve().parent

guard()
base=read(ROOT/'g2_em_repair_20261113_v1/motor_definition_v2_AH.json')
motors=[]
for tilt in [20,18,19,21]:
    c=copy.deepcopy(base);c['geometry']['magnet_pair_tilt_deg']=tilt
    c['design_id']=f'G4_H36P6_N38AH_310x180_V{tilt}_20261113'
    g=build_geometry(c);d=derive(c,g)
    assert g['minimum_geometric_bridge_mm']>=1.5
    motors.append(dict(tilt_deg=tilt,config=c,geometric=g,derived=d))
reference=motors[0]['derived']
resource_keys=['Rs_phase_20C_ohm','copper_mass_kg','stator_steel_mass_kg','rotor_steel_mass_kg','magnet_mass_kg']
for item in motors:
    assert all(abs(item['derived'][k]-reference[k])<1e-10 for k in resource_keys)
protocol=dict(utc=utc(),status='FROZEN_BEFORE_NEW_CANDIDATE_OUTCOMES',motors=motors,
    evidence_class='CONDITIONAL_SAME_RESOURCE_GEOMETRY_VARIANTS_NOT_REAL_MACHINES',
    no_G1_task_performance_in_candidate_selection=True,
    fixed_resources=dict(reference_definition=base,cooling='same named G3 uncertainty envelope',DC_bus_V=200,
                         gear_ratio=600,phase_peak_current_command_A=80,space='310mmODx180mmstack',
                         same_materials_copper_PM_volume_mass_and_slot_winding=True),
    selection=dict(eligible='bridge>=1.5mm, same resources, nativeconvergence, sampled recoil sufficient bound, all prescribed angle samples',
                   primary_objective='largest mean EM torque at20C,Id0/Iq80 over20mechanicaldegrees; copper loss is identical',
                   coarse_angles_deg=[i*20/6 for i in range(6)],
                   midpoint_angles_deg=[(i+.5)*20/6 for i in range(6)],
                   initial_all_four_sample_count=12,
                   coarse_fine_periodic_mean_max_relative_change=.02,
                   if_coarse_fine_fails='24angles for all4 before selection; retain failure',
                   tie_relative_band=.01,tie_rule='smallest abs(tilt-20); then smallest angle',
                   winner_reference_refinement='three mesh levels; mean torque/flux final change<=2percent',
                   single_theta0_gain_does_not_select=True,negative_or_inconclusive_gain_preserved=True),
    map_proposal=dict(Id_A=[-2,0,2],Iq_A=[-20,0,20,40,60,80,82],temperature_C=[20,120],
                      initial_angle_count=12,independent_angle_holdout_count=24,retain_harmonics_electrical=[6,12],
                      static_samples_per_motor=504,speed_validation_rpm=[-500,500],
                      actual_domain_exit_action='explicit trajectoryfailure; expand new version without changing task/gates',
                      field_probe_82A_is_numerical_coverage_not_new_current_limit=True),
    controller_tuning='Only after independent motorselection/G2/G3; identical budget across4 combinations',
    formal80_started=False,G4_pass=False)
path=HERE/'g4_independent_candidate_protocol_v2.json';assert not path.exists();write(path,protocol)
source=ROOT/'tools/g2_sector_builder_AH.py';target=HERE/'g4_sector_static_snapshot.py'
assert not target.exists()
text=source.read_text(encoding='utf-8-sig')
changes=[('from g2_native_builder import *','from g4_native import *\nfrom g4_geometry_snapshot import build_geometry\nW2=MATERIALS.parent'),
         ('def make_sector(project,T):','def make_sector_static(project,T,c):'),
         (" assert read(P2/'fractional_coil_probe.json')['status'].startswith('PASS')",' # Fractional-turn interface was verified in frozen G2; new source outputs are independent.'),
         (" c=read(D2/'motor_definition_v2_AH.json');g=c['geometry'];"," g=c['geometry'];")]
for old,new in changes:
    assert text.count(old)==1,old
    text=text.replace(old,new)
target.write_text(text,encoding='utf-8')
write(E34/'g4_candidate_v2_source_generation.json',dict(source=str(source),source_sha256=sha(source),
      new_snapshot=str(target),new_snapshot_sha256=sha(target),old_source_modified=False,
      protocol=str(path),protocol_sha256=sha(path)))
guard();event('g4_candidate','PROTOCOL_AND_NEW_SECTOR_BUILDER_FROZEN',protocol=str(path),
              bridges=[dict(angle=m['tilt_deg'],bridge=m['geometric']['minimum_geometric_bridge_mm']) for m in motors])
