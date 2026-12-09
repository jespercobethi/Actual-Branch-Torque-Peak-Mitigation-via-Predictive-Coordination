"""Freeze matched-angular-step signed500rpm probes and independent RPC watchdog."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,E34,read,write,sha,guard,utc,event
HERE=Path(__file__).resolve().parent
guard();choice=read(R34/'g4_candidate_selection_after24_v2.json');assert choice['selected_tilt_deg'] in [18,19,21]
source=HERE/'g4_chunk_watchdog_v2.py';target=HERE/'g4_loss_watchdog_v1.py';assert not target.exists()
text=source.read_text(encoding='utf-8')
changes=[("worker=HERE/'g4_chunk_worker_v2.py'","worker=HERE/'g4_rotating_loss_worker_v1.py'"),
         ('native_chunks_v2','native_loss_v1'),('chunk_control_v2','loss_control_v1'),
         ("stage=(p.get('stage'),len(p.get('points',[])))","stage=(p.get('stage'),len(p.get('points',[])),p.get('heartbeat'))"),
         ("now-started>1200","now-started>3300"),('CHUNK_TOTAL_HARD_TIMEOUT_1200S','LOSS_TOTAL_HARD_TIMEOUT_3300S'),
         ("read(result)['status']=='COMPLETE_BOUNDED_NATIVE_CHUNK'","read(result)['status']=='COMPLETE_SIGNED500_FINITE_LOSS_CASE'")]
for old,new in changes:
    assert old in text,old
    text=text.replace(old,new)
target.write_text(text,encoding='utf-8')
folder=HERE/'loss_jobs_v1';folder.mkdir(exist_ok=False)
protocol=dict(utc=utc(),before_signed500_outcomes=True,selected_tilt_deg=choice['selected_tilt_deg'],
              speeds_rpm=[-500,500],current_Iq_A=[0,82],current_Id_A=0,temperatures_C=[20,120],
              temporal_levels_s=[.0001,.00005,.000025],angular_steps_mechanical_deg=[.3,.15,.075],
              stop_s=.08,electrical_cycles=2,analysis_window_s=.04,half_cycle_repeat_s=.02,
              minimum_two_temporal_levels=True,spatial_levels_mm=[[5,.5],[3,.33],[2,.2]],
              mean_torque_flux_relative_gate=.02,loss_relative_gate=.05,periodicity_relative_gate=.01,
              field_power_balance_gate=.05,current_binding_error_A=1e-3,
              core_aux_not_feedback_to_field=True,MovingTorque_contains_PM_eddy=True,
              mechanical_b_not_added_as_another10W=True,
              lower_speed_model='Future nonnegative core a*abs(omega)+b*omega^2 fit, declared low-speed regularization; not fullomega^2 assertion or real identification',
              G4_pass=False)
path=HERE/'g4_signed500_protocol_v1.json';assert not path.exists();write(path,protocol)
for tilt in [20,choice['selected_tilt_deg']]:
    label=f'g4_loss_V{tilt}_T120_Q82_P500_dt100_M1_v1'
    job=dict(label=label,tilt_deg=tilt,temperature_C=120,points=[dict(id_A=0,iq_A=82,rpm=500)],
             dt_s=.0001,steel_mm=5,gap_mm=.5,protocol_sha256=sha(path))
    write(folder/(label+'.json'),job)
write(E34/'g4_signed500_preparation_v1.json',dict(protocol=str(path),sha256=sha(path),
      worker=dict(path=str(HERE/'g4_rotating_loss_worker_v1.py'),sha256=sha(HERE/'g4_rotating_loss_worker_v1.py')),
      watchdog=dict(path=str(target),sha256=sha(target)),old_watchdog_source_unchanged=True))
guard();event('g4_loss','SIGNED500_READY',protocol=str(path))
