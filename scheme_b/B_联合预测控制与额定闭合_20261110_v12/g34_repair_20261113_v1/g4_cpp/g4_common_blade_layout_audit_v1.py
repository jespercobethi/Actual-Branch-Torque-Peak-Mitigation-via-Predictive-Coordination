"""Bind the user-supplied end view and check the existing one-blade shaft model."""
import argparse
from pathlib import Path

import numpy as np

from g4_cpp_common import HERE, REPORTS, canonical_hash, guard, read, sha, utc, write_new
from g4_backend import NativePlant, model_dict, model_from_dict
from g4_cpp_validate_v1 import plant, synthetic
from g4_fourway_driver_v2 import rhs as py_rhs
from g4_signed_cycle_run_v1 import SignedCycleBackend


def source(p):
    return dict(path=str(p),sha256=sha(p))


def check_layout(image, receipt_path, output):
    guard()
    assert image.resolve().parent == output.resolve().parent == REPORTS.resolve()
    assert sha(image) == '8bf458ebc447965d77485dcfc0ba450528e807412007bfbec865581faa7c1594'
    receipt=read(receipt_path)
    assert receipt['actual_exit_code']==0 and receipt['dll_sha256']==sha(receipt['dll'])
    backend=SignedCycleBackend(receipt['dll'])
    angular=model_dict(synthetic())
    angular['terms'].append([0,0,1,'sin'])
    for plane in angular['coefficients']:
        plane.append(.05)
    motor=model_from_dict(angular)
    m=plant(motor)
    native=NativePlant(backend,m)
    checks=[]
    base=np.zeros(14);voltage=np.zeros((3,2));temperature=np.full(3,80.)
    positions=(('top',0),('lower_right',120),('lower_left',240))
    for j,(position,bearing_azimuth) in enumerate(positions):
        x=base.copy();x[4*j]=.018;x[4*j+1]=.012
        x[4*j+2]=.1;x[4*j+3]=5.0
        derivatives,diag=native.rhs(x,voltage,0.,temperature)
        dpy,pp=py_rhs(x,voltage,m,0.,temperature,np.zeros(3))
        angles=x[[0,4,8]];rpm=x[[1,5,9]]
        branch=(np.asarray(m.k)*(angles/np.asarray(m.N)-x[12])+
                np.asarray(m.c)*(rpm/np.asarray(m.N)-x[13]))
        np.testing.assert_allclose(diag['actual_branch_torque_Nm'],branch,rtol=0.,atol=1e-11)
        np.testing.assert_allclose(pp['actual_branch_torque_Nm'],branch,rtol=0.,atol=1e-11)
        assert np.flatnonzero(branch).tolist()==[j] and branch[j]>0
        assert abs(derivatives[13]-branch.sum()/m.Jbeta)<1e-13
        np.testing.assert_allclose(dpy,derivatives,rtol=0.,atol=1e-9)
        # Direct independent use of EACH LOCAL rotor angle. A fixture h=1 harmonic
        # makes spurious addition of a 120°/240° installation azimuth detectable.
        em=np.asarray([motor.electrical_rhs(x[4*i+2:4*i+4],voltage[i],
                      motor.pole_pairs*x[4*i],temperature[i],x[4*i+1])['torque_Nm'] for i in range(3)])
        err=float(abs(em-diag['actual_em_torque_Nm']).max())
        assert err<1e-11
        expected=(em-branch/np.asarray(m.N)-np.asarray(m.b)*rpm)/np.asarray(m.rotor_J)
        np.testing.assert_allclose(derivatives[[1,5,9]],expected,rtol=0.,atol=1e-9)
        checks.append(dict(branch=j+1,view_placement=position,clockwise_mount_center_azimuth_deg=bearing_azimuth,
            states_in_1_based_record=list(range(4*j+1,4*j+5)),sample_branch_torque_Nm=branch.tolist(),
            blade_acceleration_rad_s2=float(derivatives[13]),nominal_local_rotor_electrical_angle_test_error_Nm=err))
    native.close()
    root=HERE.parent/'g4_experiment_protocol_root_v2.json'
    body=dict(schema='B_G4_USER_LAYOUT_AND_COMMON_BLADE_SOFTWARE_AUDIT_V1',utc=utc(),image=source(image),
        scope='Conceptual one-blade end view along the pitch axis; no dimension or hardware validation.',
        outer_ring='Fixed relative to hub. Each pinion, reducer casing and stator support is carried by the hub side.',
        inner_ring='Internal gear/inner ring attached to one blade. It is the common pitch output.',
        branch_axis_label='Installation azimuth sets drawing locations only. Each motor map uses its own shaft angle.',
        common_blade_state_indices_1_based=[13,14], topology=['separate motor','separate reducer','separate pinion','common internal ring'],
        three_branches=checks,compile_receipt=source(receipt_path),protocol=source(root),source=source(Path(__file__)),
        physical_mounting_feasibility_validated=False,rotor_mesh_phase_identified_from_installation_positions=False,
        all_existing_programs_and_thresholds_unchanged=True,synthetic_software_test_only=True,G4_pass=False)
    write_new(output,dict(body,content_sha256=canonical_hash(body)))
    print('G4_LAYOUT_COMMON_BLADE_AUDIT_PASS 3/3',output,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('image','receipt','out'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    check_layout(a.image,a.receipt,a.out)
