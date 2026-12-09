"""Apply the pre-outcome pool/tie rules only after required all4 24angle data."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,W34,read,write,sha,guard,utc,event
HERE=Path(__file__).resolve().parent


def main():
    guard();plan=read(HERE/'g4_independent_candidate_protocol_v3.json')
    prior=read(R34/'g4_candidate_periodic_v1.json')
    result=[];sources=[dict(path=str(R34/'g4_candidate_periodic_v1.json'),sha256=sha(R34/'g4_candidate_periodic_v1.json'))]
    for tilt in [18,19,20,21]:
        old=[r for r in prior['points'] if r['tilt_deg']==tilt];assert len(old)==12
        new=[]
        for b in [0,1]:
            label=f'g4_c24_V{tilt}_b{b:02d}_v2'
            path=W34/'g4/native_chunks_v2'/label/'worker_result.json'
            watchdog=read(W34/'g4/chunk_control_v2'/label/'watchdog_result.json');assert watchdog['complete']
            case=read(path);assert case['status']=='COMPLETE_BOUNDED_NATIVE_CHUNK' and case['old_variation_hashes_exact']
            new+=case['points'];sources.append(dict(path=str(path),sha256=sha(path)))
        assert len(new)==12
        allrows=sorted(old+new,key=lambda r:r['angle_deg'])
        assert np.max(abs(np.array([r['angle_deg'] for r in allrows])-np.arange(24)*20/24))<1e-10
        assert all(r['id_A']==0 and r['iq_A']==80 and r['temperature_C']==20 for r in allrows)
        torques=np.array([r['torque_Nm'][-1] for r in allrows]);mean24=float(torques.mean())
        mean12=float(np.mean([r['torque_Nm'][-1] for r in old]));change=abs(mean24-mean12)/max(abs(mean24),1.)
        phys=all(r['finite_static_checks_pass'] and r['saved_snapshot_H_sufficient_bound']['all_pass'] for r in allrows)
        result.append(dict(tilt_deg=tilt,mean24_torque_Nm=mean24,mean12_torque_Nm=mean12,
                           relative12_to24=change,finite_static_and_H_checks=phys,converged=change<=.02,
                           same_copper_loss_W=1.5*plan['motors'][0]['derived']['Rs_phase_20C_ohm']*80**2))
    report=dict(utc=utc(),candidate_pool_deg=[18,19,21],reference_only_deg=20,motors=result,sources=sources,
                frozen_protocol_sha256=sha(HERE/'g4_independent_candidate_protocol_v3.json'),
                old_v1_provisional19_is_not_final=True,no_G1_task_performance_used=True,G4_pass=False)
    if all(r['converged'] for r in result):
        pool=[r for r in result if r['tilt_deg'] in [18,19,21] and r['finite_static_and_H_checks']]
        assert pool
        best=max(r['mean24_torque_Nm'] for r in pool)
        tied=[r for r in pool if r['mean24_torque_Nm']>=best*(1-plan['selection']['tie_relative_band'])]
        selected=min(tied,key=lambda r:(abs(r['tilt_deg']-20),r['tilt_deg']))
        reference=next(r for r in result if r['tilt_deg']==20)
        report.update(status='SELECTED_BY_FROZEN_INDEPENDENT24ANGLE_RULE',selected_tilt_deg=selected['tilt_deg'],
                      mean_difference_vs_reference_Nm=selected['mean24_torque_Nm']-reference['mean24_torque_Nm'],
                      relative_mean_difference_vs_reference=selected['mean24_torque_Nm']/reference['mean24_torque_Nm']-1,
                      motor_G2_G3_qualification_pending=True,
                      qualification_requirements=['three_mesh_anchors','temperature_and_angle_holdout','full_signed_map','signed500rpm_loss','conditional_G3'])
    else:report.update(status='ALL4_48ANGLE_REFINEMENT_REQUIRED_BEFORE_SELECTION',selected_tilt_deg=None)
    out=R34/'g4_candidate_selection_after24_v2.json';assert not out.exists();write(out,report);guard()
    event('g4_selection','24ANGLE_RULE_APPLIED',status=report['status'],selected_tilt_deg=report['selected_tilt_deg'],report=str(out))

if __name__=='__main__':main()
