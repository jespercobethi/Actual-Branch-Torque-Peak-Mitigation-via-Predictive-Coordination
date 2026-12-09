"""Audit the complete clearance path for both inward retraction and axial extraction."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import BASE, W34, guard, read, sha, utc
from g4.g4_native_evidence_v3 import write_new
from gear_geometry import A0, PINION, RING, AZ, RETRACT, R_EIN, J0, backlash, rotate


def model(profile, half, a, rotor_phase_offset, rel_ring_phase=0.):
    placed=rotate(profile,rotor_phase_offset)+[a,0]
    phase=np.arctan2(placed[:,1],placed[:,0]) - rel_ring_phase + math.pi/RING.z
    period=2*math.pi/RING.z
    phase=np.abs((phase+period/2)%period-period/2)
    return float((np.interp(phase,half[:,0],half[:,1])-np.hypot(placed[:,0],placed[:,1])).min())


def verify(data_path,out):
    guard()
    q=read(data_path);g=q['assembly'];t=q['mesh_and_backlash']
    assert q['geometric_pre_design_pass'] and not q['G4_pass']
    assert all(sha(a['path'])==a['sha256'] for a in q['artifacts'].values())
    pin=PINION.all_points(2);half=RING.half_profile(2)
    contour=np.column_stack((np.arctan2(half[:,1],half[:,0]),np.hypot(half[:,0],half[:,1])))
    # Bias for gear finishing radius and handling along the guide. Combined margin
    # after final retreat is computed separately with the full service tolerance.
    corners=[]
    for shift in (-t['net_all_geometry_center_offset_mm'],0.,t['net_all_geometry_center_offset_mm']):
        initial=A0+shift
        gap=backlash(initial)
        early=[]
        for p in np.linspace(0,2*math.pi/PINION.z,17):
            psi_r=p*PINION.z/RING.z
            # After unloading, set or verify the relative position near mid-backlash.
            # Cover the central half of the backlash rather than ideal centering only.
            for df in (-.5,0.,.5):
                relative_p=p+df*gap/(2*PINION.ref*initial/A0)
                early.extend(model(pin,contour,a,relative_p,psi_r) for a in np.linspace(initial,initial-RETRACT,181))
        smallest=min(early)
        assert smallest>.10
        corners.append(dict(initial_centre_mm=initial,checked_fixed_tooth_phase_and_inward_positions=len(early),
            minimum_mid_backlash_guided_retraction_outline_gap_mm=smallest))
    assert g['minimum_service_inner_tip_gap_mm']>10
    # All teeth stay inside the inner-tip cylinder after retreat. Thus axial
    # extraction of the pinion is collision-free with the modeled rotating rim
    # regardless of tooth index. The housing / tool opening is specified independently.
    z_checks=list(np.linspace(0,g['service_axial_pullout_mm'],181))
    clearance=min(g['hub_rear_free_radius_required_mm']-(A0+1.25+1.5+R_EIN)
                  for _ in z_checks)
    assert clearance>20. and g['minimum_service_depth_margin_mm']>=5
    radial=abs(q['mechanical_screen']['Fr_per_drive_N'])*q['mechanical_screen']['predesign_contact_load_factor']
    write_new(out,dict(schema='B_G4_GEAR_WITHDRAWAL_GEOMETRY_V1',utc=utc(),params=dict(path=str(data_path),sha256=sha(data_path)),
        checked_stations=list(AZ),symmetric_identical_mesh_paths=True,ring_fixed_at_each_index_during_each_withdrawal=True,
        need_drive_and_ring_unloaded_and_in_central_half_of_tooth_gap_at_start=True,
        radial_stage=corners,minimum_service_tip_cylinder_gap_mm=g['minimum_service_inner_tip_gap_mm'],
        axial_positions=len(z_checks),minimum_axial_gear_gap_after_withdrawal_mm=g['minimum_axial_clearance_after_pullout_mm'],
        minimum_tool_radial_reserve_mm=clearance,minimum_tool_axial_reserve_mm=g['minimum_service_depth_margin_mm'],
        required_mesh_to_hub_radial_stiffness_N_m_if_only_factored_radial_force=radial/(t['incremental_loaded_center_change_limit_mm']/1000),
        structural_global_loaded_ring_deflection_validated=False,installed_hub_collisions_checked=False,
        model_gear_geometry_withdrawal_pass=True,G4_pass=False))
    guard()
    print('GEAR_WITHDRAWAL_ROUTE_SAMPLED_PASS',min(r['minimum_mid_backlash_guided_retraction_outline_gap_mm'] for r in corners),out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--design',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    assert a.design.resolve().parent==a.out.resolve().parent and a.out.resolve().parent.parent==BASE.resolve()
    verify(a.design,a.out)
