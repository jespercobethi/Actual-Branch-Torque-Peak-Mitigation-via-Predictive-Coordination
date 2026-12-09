"""Freeze bounded recovery, mandatory24-angle refinement and signed-map scope."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,R34,E34,W34,read,write,sha,guard,utc,event
HERE=Path(__file__).resolve().parent
guard();folder=HERE/'chunk_jobs_v2';folder.mkdir(exist_ok=False)
for T in [20,120]:
    label=f'g4_probe_ref_T{T}_p171_v2'
    job=dict(label=label,tilt_deg=20,temperature_C=T,
             points=[dict(global_index=171,id_A=2,iq_A=-20,angle_deg=5.)],
             purpose='Fresh independent replay of the first missing native variation; no old project opened',
             max_points_per_project=8,cores=1,external_stage_hard_timeout_s=150,
             external_build_hard_timeout_s=360,owned_private_memory_cap_GiB=2.5)
    write(folder/(label+'.json'),job)
plan=read(HERE/'g4_independent_candidate_protocol_v3.json')
report=read(R34/'g4_candidate_periodic_v1.json')
needs24=any(m['mean6_vs12_relative']>.02 for m in report['motors'])
assert needs24
protocol=dict(utc=utc(),schema='B_G4_RECOVERY_SIGNED_MAP_V2',
    prior_candidate_protocol_sha256=sha(HERE/'g4_independent_candidate_protocol_v3.json'),
    previous_screen_status='PROVISIONAL_ONLY_PENDING_MANDATORY24ANGLE_ALL4',
    trigger=[dict(tilt_deg=m['tilt_deg'],mean6_vs12_relative=m['mean6_vs12_relative']) for m in report['motors'] if m['mean6_vs12_relative']>.02],
    candidate_pool_deg=[18,19,21],reference_only_deg=20,
    added_selection_angles_deg=[(k+.5)*20/12 for k in range(12)],
    final_selection='Use all4 24-angle means after12-to24 convergence<=2percent; among18/19/21 use original1percent tie and closest20/lower-angle rule. Keep negative gains.',
    map_Id_A=[-2,0,2],map_Iq_A=[-82,-80,-60,-40,-20,0,20,40,60,80,82],
    map_temperatures_C=[20,120],map_angle_count=12,map_points_per_motor=792,
    negative_expansion='Directnative samples; no assumed symmetry and no limit change',
    phi0='Originalfrozen AH dq axis retained including its numerical offset',
    reuse='Only validated old native-axis/value hashes and complete rawCSV/H files; old342 points remain read-only',
    max_points_per_native_project=8,max_concurrent_workers=2,requested_cores_each=1,
    external_watchdog=dict(stage_RPC_s=150,build_s=360,total_chunk_s=1200,owned_private_GiB=2.5),
    formal_G4_tasks=0,G4_pass=False,real_thermal_rating_pass=False)
path=HERE/'g4_recovery_signed_map_protocol_v2.json';assert not path.exists();write(path,protocol)
for motor in plan['motors']:
    tilt=motor['tilt_deg'];points=[dict(id_A=0,iq_A=80,angle_deg=a) for a in protocol['added_selection_angles_deg']]
    for index in range(0,len(points),6):
        label=f'g4_c24_V{tilt}_b{index//6:02d}_v2'
        write(folder/(label+'.json'),dict(label=label,tilt_deg=tilt,temperature_C=20,points=points[index:index+6],
              purpose='Mandatoryall4 midpoint refinement from frozen coarse/fine rule',protocol_sha256=sha(path)))
write(E34/'g4_recovery_jobs_v2_frozen.json',dict(protocol=str(path),sha256=sha(path),
      worker_sources=[dict(path=str(HERE/n),sha256=sha(HERE/n)) for n in ['g4_chunk_worker_v2.py','g4_chunk_watchdog_v2.py']],
      jobs=[dict(path=str(p),sha256=sha(p)) for p in sorted(folder.glob('*.json'))]))
guard();event('g4_recovery','JOBS_FROZEN',protocol=str(path),jobs=len(list(folder.glob('*.json'))))
