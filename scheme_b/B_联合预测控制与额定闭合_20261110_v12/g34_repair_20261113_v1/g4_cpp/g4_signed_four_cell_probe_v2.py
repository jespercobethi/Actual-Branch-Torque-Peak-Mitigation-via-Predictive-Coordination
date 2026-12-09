"""Execute all four software cells on one already-observed 6 s task, with raw readback."""
from g4_cpp_common import WORK, EVIDENCE, REPORTS, guard, read, sha, utc, write_new
from pathlib import Path
from dataclasses import replace
import argparse
import numpy as np
from scipy.io import loadmat
from g4_b4_input_v2 import read_b4, task_from_b4
from g4_fast_regression_v1 import from_cache_spec, actual_plant
from g4_nominal_cache_fullH_v1 import NominalSpec
from g4_port_contract_v2 import HeldIqNominalPort
from g4_signed_cycle_run_v1 import SignedCycleBackend, run_software_pair_member
from g4_signed_loss_regression_v1 import fixture
from g4_signed_nominal_cache_v1 import build_signed_cache
from g4_joint_metrics_v1 import reconstruct


def main(tag,build):
    guard()
    build_record=EVIDENCE/(build+'_compile_receipt.json'); r=read(build_record)
    assert r['actual_exit_code']==0 and r['dll_sha256']==sha(r['dll'])
    assert sha(r['generated']['path'])==r['generated']['sha256']
    assert sha(r['source_signed_receipt']['path'])==r['source_signed_receipt']['sha256']
    backend=SignedCycleBackend(r['dll'])
    folder=WORK/'validation'/tag; folder.mkdir(parents=True,exist_ok=False)
    old=read(REPORTS/'g4_port_regression_v2_20261113a_software_regression.json')
    p=Path(old['old_input']['path']); source=read_b4(p); assert source['source_sha256']==old['old_input']['sha256']
    task=task_from_b4(source,'READ_ONLY_OLD_K001_SIGNED_SOFTWARE_PROBE')
    source_cache=Path(old['policies'][0]['raw_directory']).parent/'old_linear_nominal_cache_new_full20.json'
    oldnom=from_cache_spec(read(source_cache)['nominal_input'],NominalSpec)
    received=read(EVIDENCE/'g4_actor_build_v1_20261113a_actor_compile_receipt.json')
    roles={p['policy']:p for p in received['profiles']}
    loss0,_=fixture(); rows=[]; raw_rows=[]; timed_duplicate=None
    meta=p.with_name(p.stem+'_metadata.mat'); config=loadmat(meta,simplify_cells=True)['cfg']; sc=config['scenario']
    for model,mult in [('software_A',1.),('software_B',1.07)]:
        spec=replace(oldnom,motor_design_id=model)
        losses=(replace(loss0,values_W=mult*loss0.values_W,source_metadata={'scope':'SOFTWARE_FIXTURE','hypothesis':model}),)*3
        cache=build_signed_cache(spec,losses,backend);write_new(folder/(model+'_nominal.json'),cache)
        actual=actual_plant(source,spec,cache)
        for method in ('policy0_window','risk_s45_e1000_a10'):
            actor=HeldIqNominalPort(spec,cache,backend,roles[method]['dll'],method,gain_scale=1.,
                tuning_budget_sha256='NO_OPTIMIZATION_FIXED_SOFTWARE_FIXTURE',retain_history=False,nominal_losses=losses)
            assert roles[method]['actual_exit_code']==0 and roles[method]['sha256']==actor.dll_sha256
            def run(timed,dst):
                return run_software_pair_member(task=task,plant=actual,actor=actor,losses=losses,backend=backend,
                    friction=source['friction'],substeps=source['substeps'],out=dst,use_timer=timed)
            dest=folder/(model+'__'+method)
            try:
                v=run(True,dest); raw_rows.append(v)
                print('SIGNED_CELL',model,method,v['completed'],v['failure'],v['p99_ms'],v['max_ms'],flush=True)
                if model=='software_A' and method=='policy0_window':
                    timed_duplicate=run(False,folder/'untimed_reference_same_physics')
            finally:actor.close()
            if not v['completed']:continue
            signals={k:np.load(x['path'],mmap_mode='r',allow_pickle=False) for k,x in v['raw'].items()}
            metrics,checks,tau=reconstruct(time=task.times,state=signals['state'],angle_ref=task.reference,
                true_cap=task.true_capacity,received_cap=task.received_capacity,voltage=signals['voltage'],
                iq_applied=signals['Iq_applied'],iq_requested=signals['Iq_requested'],gear_ratio=actual.N,
                stiffness=actual.k,diffusion=actual.c,bus_V=actual.bus_V,
                ref_end_s=sc['reference_start']+sc['reference_duration'],
                cap_events_s=np.atleast_2d(sc['capacity_schedule'])[1:,0],fallback_steps=0)
            delta=float(abs(tau[:-1]-signals['ledger'][:,:3]).max())
            if delta>1e-8:raise ValueError(f'TORQUE_LEDGER_ERROR {delta}')
            cons=float(abs(signals['outer_packet'][:,16:18]).max())
            rows.append(dict(model=model,policy=method,metrics=metrics,checks=checks,
                             elapsed_ms_p99=v['p99_ms'],elapsed_ms_max=v['max_ms'],cycles=v['online_cycles'],
                             absolute_max_outer_residual_or_violation_Nm=cons,branch_torque_readback_error_Nm=delta,
                             result=dict(path=str(dest/'result.json'),sha256=sha(dest/'result.json'))))
            del signals
    all_complete=len(rows)==4
    hashes_match=bool(timed_duplicate and timed_duplicate['completed'] and raw_rows[0]['completed'] and
                      all(raw_rows[0]['raw'][k]['sha256']==timed_duplicate['raw'][k]['sha256']
                          for k in ('state','ledger','voltage','Iq_requested','Iq_applied')))
    pair_ok=(len({v['physical_task_sha256'] for v in raw_rows})==1 and
             all(len({v['realization_sha256'] for v in raw_rows if v['motor_design']==motor})==
                 len({v['nominal_model_sha256'] for v in raw_rows if v['motor_design']==motor})==1
                 for motor in ('software_A','software_B')))
    v_out=REPORTS/(tag+'.json')
    write_new(v_out,dict(utc=utc(),status='COMPLETE_SOFTWARE_ONLY' if all_complete and hashes_match and pair_ok else 'FAILED_SOFTWARE_PROBE_RETAINED',
        reused_exogenous_original=p.as_posix(),reused_exogenous_sha256=source['source_sha256'],
        four_cells_receive_same_task=pair_ok,timed_untimed_physical_files_byte_identical=hashes_match,
        completed=len(rows),raw_receipts=raw_rows,comparisons=rows,backend_sha256=r['dll_sha256'],
        formal_G4_trajectories=0,actual_V20_V21_used=False,hardware_WCET=False,
        performance_or_timing_acceptance_granted=False,timer_interference='Native Maxwell queue concurrent; diagnostic only.',
        scope='Old K001 input; both motors are analytic software fixtures. All 6000 cycles per cell retained.',G4_pass=False))
    guard()
    if not(all_complete and hashes_match and pair_ok):raise RuntimeError('SOFTWARE_PROBE_FAILED see '+str(v_out))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);p.add_argument('--build-tag',required=True);a=p.parse_args()
    assert all(t.isascii() and t.replace('_','').isalnum() for t in (a.tag,a.build_tag))
    main(a.tag,a.build_tag)
