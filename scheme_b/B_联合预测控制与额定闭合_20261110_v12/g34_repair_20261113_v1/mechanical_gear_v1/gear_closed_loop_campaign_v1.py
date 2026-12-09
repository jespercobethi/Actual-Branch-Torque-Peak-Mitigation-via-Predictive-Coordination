"""Paired, full closed-loop sensitivity using the old observed 96 input tasks only."""
import argparse
from pathlib import Path
import os
import re
import shutil
import struct
import subprocess
import sys

import numpy as np
from scipy.io import loadmat

from gear_study_model_v1 import BYTES
from gear_study_model_v1 import HERE, ROOT, W34, guard, read, save, sha, src, utc
sys.path[:0]=[str(HERE.parent/'g4_cpp'),str(HERE.parent/'g4'),str(ROOT/'tools')]
import common
from early_refined_binary import output as window_out
from v36_binary import output as risk_out
from v6_numeric import inputs
from g4_joint_metrics_v1 import reconstruct, compare_paired

GEAR=ROOT.parent/'机械齿形与装配设计_20261119_v1/gear_design_numeric.json'
REPORTS=ROOT/'reports/g34_repair_20261113_v1'
WORK=W34/'mechanical_gear_dynamics_20261119w'
REUSE=REPORTS/'g4_recheck_g1_metrics_20261118a.json'
CONTROL=ROOT/'config/active_controller_current.json'
GIB=2**30
RISK='risk_s45_e1000_a10'
PROBES=('V003','V067','S003','S011')


def mechanics(state,true,half):
    N=true[18:21]; k=true[21:24]; c=true[24:27]
    delta=state[:,[0,4,8]]/N-state[:,12,None]
    rate=state[:,[1,5,9]]/N-state[:,13,None]
    if half==0:
        return k*delta+c*rate,delta,rate,c*rate*rate
    side=np.sign(delta)
    gapless=np.maximum(abs(delta)-half,0.)
    spring=side*gapless
    load=side*np.maximum(k*gapless+c*side*rate,0.)
    load[gapless==0.]=0.
    dissip=(load-k*spring)*rate
    assert float(dissip.min())>-1e-8
    return load,delta,rate,dissip


def make_reconstruct():
    import inspect
    from g4_joint_metrics_v1 import __dict__ as lib
    text=inspect.getsource(reconstruct)
    text=text.replace('def reconstruct(*,','def paired_reconstruct(*, physical_tau,',1)
    mark='    tau = k*(x[:, [0, 4, 8]]/N - x[:, 12, None]) + c*(omega/N - nu[:, None])'
    assert text.count(mark)==1
    text=text.replace(mark,"    tau = finite(physical_tau,(n,3),'reconstructed physical gear torque')")
    ns=dict(lib)
    exec(compile(text,'<independent raw gear torque metric readout>','exec'),ns)
    return ns['paired_reconstruct']


METRICS=make_reconstruct()


def models():
    g=read(GEAR)
    assert g['geometric_pre_design_pass'] and not g['mechanical_data_integrated_into_frozen_G4']
    widths=g['mesh_and_backlash']
    r=g['ring']['reference_radius_mm']
    nom=(widths['cold_backlash_tangential_target_mm']/r+np.deg2rad(widths['reducer_at_blade_deg']))/2
    worst=np.deg2rad(widths['bounded_total_reversal_travel_deg'])/2
    J=g['gear_pinions_blank_and_rotating_rim_inertia']
    ring=J['ring']['own_rotation_polar_inertia_kg_m2']
    pin=J['single_pinion']['own_rotation_polar_inertia_kg_m2']/80**2
    assert 0<nom<worst<.001 and 0<ring<4000 and 0<pin<.001
    return {n:tuple(float(x) for x in v) for n,v in dict(
        old=(0,0,0),backlash_only=(nom,0,0),inertia_only=(0,ring,pin),
        nominal_both=(nom,ring,pin),worst_gap_both=(worst,ring,pin)).items()}


def read_trace(path):
    with path.open('rb') as f:
        assert f.read(8)==b'B4GEAR01'
        n,o,sub,reserved=struct.unpack('<4I',f.read(16))
        flags=struct.unpack('<3d',f.read(24))
        assert (n,o,reserved)==(60001,6000,0) and sub in (1,2,4,8,16)
    assert path.stat().st_size==BYTES
    u=np.memmap(path,dtype='<f8',offset=48,mode='r',shape=((n-1)*20+14+o*3,))
    both=u[:(n-1)*20].reshape(-1,20)
    state=np.vstack((both[:,:14],u[(n-1)*20:(n-1)*20+14]))
    req=u[(n-1)*20+14:].reshape(o,3)
    voltage=both[:,14:].reshape(-1,3,2)
    return state,voltage,req,sub,flags


def base_sources():
    active=read(CONTROL)
    assert active['status']=='ACTIVE_G1_ACCEPTED_CONTROLLER' and active['policy']==RISK
    assert sha(active['certificate'])==active['certificate_sha256']
    assert sha(active['pipeline'])==active['pipeline_sha256']
    old=read(REUSE)
    assert old['all_rows_match_frozen_csv'] and old['all_decisions_match'] and old['task_pairs']==96
    for p,h in old['source_files'].items():
        assert sha(p)==h
    pairs={}
    do=Path(active['accepted_inputs'])
    for entry in old['rows']:
        met=entry['metrics']; c=met['case_id']; role='risk' if met['variant']==RISK else 'window'
        assert met['variant'] in ('window_cost',RISK)
        meta=do.parent/'inputs'/(c+'_metadata.mat')
        p=dict(case=c,input=do/(c+'_calibrated_input.bin'),meta=meta,input_sha=entry['input_sha256'],
               meta_sha=entry['metadata_sha256'],group=entry['group'],cls=met['scenario_class'],old={})
        pair=pairs.setdefault(c,p)
        assert all(pair[k]==p[k] for k in p if k!='old') and role not in pair['old']
        pair['old'][role]=entry
    assert len(pairs)==96 and sum(x['group']=='primary' for x in pairs.values())==80
    assert all(set(v['old'])=={'window','risk'} for v in pairs.values())
    return pairs


def bind(d):
    assert sha(d['input'])==d['input_sha'] and sha(d['meta'])==d['meta_sha']
    b=inputs(d['input'])
    cfg=loadmat(d['meta'],simplify_cells=True)['cfg']
    sc=cfg['scenario']; p=cfg['plant']; x=b['true']
    assert int(cfg['sample']['class'])==d['cls']
    assert np.array_equal(x[18:21],p['N']) and np.all(x[18:21]==600)
    assert np.array_equal(x[21:24],p['k']) and np.array_equal(x[24:27],p['c'])
    assert x[-1]==p['Udc'] and len(b['t'])==60001
    with d['input'].open('rb') as fp:
        raw=fp.read(32)
    sub0=struct.unpack('<6I',raw[8:])[2]
    return b,cfg,sc,sub0


def run_cell(plan, folder, exes, d, b, cfg, sc, sub0, role, scenario, factor=1, compare_old=False):
    c=d['case']; params=plan[scenario]
    out=folder/'raw'/f'{c}__{role}__{scenario}__x{factor}.bin'
    log=out.with_suffix('.log')
    exe=exes[role]
    assert sha(exe['path'])==exe['sha256']
    argv=[exe['path'],str(d['input']),str(out),*(repr(v) for v in params),str(factor)]
    with log.open('xb') as s:
        proc=subprocess.run(argv,stdout=s,stderr=subprocess.STDOUT,cwd=folder,env=dict(os.environ),timeout=120,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    row=dict(case=c,group=d['group'],class_id=d['cls'],role=role,scenario=scenario,step_factor=factor,
             input_sha256=d['input_sha'],closed_loop_job_exit_code=proc.returncode,log=src(log),
             binary=src(out) if out.is_file() else None)
    if proc.returncode!=0:
        return dict(row,failure='Compiled closed loop exited nonzero; retain any partial trace')
    state,voltage,req,sub,actual=read_trace(out)
    assert sub==sub0*factor and actual==params
    half,jb,jm=params
    tau,delta,drate,nonnegative=mechanics(state,b['true'],half)
    peaks=np.max(abs(tau),axis=0)
    record=re.search(r'GEAR_STUDY_DONE n=60001 sub=(\d+) peaks= (.*)',log.read_text(encoding='utf-8'))
    assert record and int(record[1])==sub and np.max(abs(peaks-np.fromstring(record[2],sep=' ')))<1e-8
    hold=np.repeat(req,10,axis=0); applied=np.clip(hold,-b['capacity_true'][:-1],b['capacity_true'][:-1])
    metric,checks,_=METRICS(physical_tau=tau,time=b['t'],state=state,angle_ref=b['ref'],
        true_cap=b['capacity_true'],received_cap=b['capacity_reported'],voltage=voltage,iq_applied=applied,iq_requested=hold,
        gear_ratio=b['true'][18:21],stiffness=b['true'][21:24],diffusion=b['true'][24:27],bus_V=b['true'][-1],
        ref_end_s=sc['reference_start']+sc['reference_duration'],cap_events_s=np.atleast_2d(sc['capacity_schedule'])[1:,0],
        fallback_steps=0,excess_limit_Nm=cfg['w3_eval_limit_Nm'])
    row.update(metrics=dict(case_id=c,scenario_class=d['cls'],**metric),checks=checks,
               expected_peak_by_branch_Nm=peaks.tolist(),new_true_blade_inertia=b['true'][28]+jb,
               new_true_motor_inertia=(b['true'][12:15]+jm).tolist(),
               gap_fraction_per_branch=(np.mean(abs(delta)<=half,axis=0).tolist() if half>0 else None),
               contact_loss_per_branch_J=(np.sum(nonnegative[:-1],axis=0)*b['dt']).tolist())
    with out.open('rb') as f:
        assert f.read(8)==b'B4GEAR01'
    if compare_old:
        p=Path(d['old'][role]['raw_output']);assert sha(p)==d['old'][role]['output_sha256']
        old=(risk_out if role=='risk' else window_out)(p)
        raw_assertions={
            'state':np.array_equal(state,old['x']),
            'applied_voltage':np.array_equal(voltage.reshape(-1,6),old['voltage']),
            'held_outer_request':np.array_equal(hold,old['iq_requested']),
            'applied_Iq':np.array_equal(applied,old['iq_applied']),
            'drive_branch_torque':np.array_equal(tau,old['tau'])}
        if not all(raw_assertions.values()):
            difference=dict(state=float(abs(state-old['x']).max()),
                applied_voltage=float(abs(voltage.reshape(-1,6)-old['voltage']).max()),
                held_outer_request=float(abs(hold-old['iq_requested']).max()),
                applied_Iq=float(abs(applied-old['iq_applied']).max()),
                branch_torque=float(abs(tau-old['tau']).max()))
            row.update(failure='Compact original-model replay not exactly equal to frozen raw',
                       zero_gap_zero_deltaJ_exact=raw_assertions,maximum_differences=difference)
        else:
            row['zero_gap_zero_deltaJ_exact']=raw_assertions
    return row


def compare_metrics(b,c):
    def mean(rows,key): return float(np.mean([m[key] for m in rows]))
    assert len(b)==len(c)>0
    id=[m['case_id'] for m in b]
    assert id==[m['case_id'] for m in c]
    heavy=np.asarray([m['scenario_class']==3 for m in b])
    fld={}
    for key in ('tau_peak_Nm','angle_rmse_deg','reverse_duration_s','current_peak_A','capacity_share_rms_Nm'):
        x=np.asarray([m[key] for m in b]);y=np.asarray([m[key] for m in c]);delta=y-x
        idx=int(np.argmax(delta))
        fld[key]=dict(old_all=float(x.mean()),new_all=float(y.mean()),mean_change=float(delta.mean()),
                      worst_increase_case=id[idx],worst_increase=float(delta[idx]),
                      old_heavy=float(x[heavy].mean()),new_heavy=float(y[heavy].mean()),
                      heavy_mean_change=float(delta[heavy].mean()))
    for key in ('completion_observed','tail_settled_observed','legacy_software_failure'):
        fld[key]=dict(old=sum(m[key] for m in b),new=sum(m[key] for m in c),
                      changed_cases=[a['case_id'] for a,z in zip(b,c) if a[key]!=z[key]])
    for key in ('completion_confirmed_s','tail_settled_confirmed_s'):
        both=[(a,z) for a,z in zip(b,c) if a[key] is not None and z[key] is not None]
        fld[key]=dict(paired_uncensored=len(both),old_mean=mean([a for a,_ in both],key) if both else None,
                      new_mean=mean([z for _,z in both],key) if both else None)
    return fld


def reduce(pairs, records):
    rows={(r['case'],r['role'],r['scenario'],r['step_factor']):r for r in records}
    bad=[r for r in records if 'failure' in r]
    if bad:
        return dict(status='NOT_ADMITTED_NUMERICAL_OR_REPLAY_FAILURE',failures=bad,G4_pass=False)
    result={}
    for group in ('primary','stress'):
        cases=sorted(c for c,d in pairs.items() if d['group']==group)
        def metrics(role, scenario):
            if scenario=='old': return [pairs[c]['old'][role]['metrics'] for c in cases]
            return [rows[c,role,scenario,1]['metrics'] for c in cases]
        scopes=('old','nominal_both') if group=='primary' else ('old','nominal_both','worst_gap_both')
        comparison={s:compare_paired(zip(metrics('window',s),metrics('risk',s))) for s in scopes}
        effects={s:compare_metrics(metrics('risk','old'),metrics('risk',s)) for s in
                 ('backlash_only','inertia_only','nominal_both')+(() if group=='primary' else ('worst_gap_both',))}
        factorial={}
        for key in ('tau_peak_Nm','angle_rmse_deg'):
            m={k:np.array([r[key] for r in metrics('risk',k)]) for k in ('old','backlash_only','inertia_only','nominal_both')}
            factorial[key]=dict(gap_effect=np.mean(m['backlash_only']-m['old']).item(),
                inertia_effect=np.mean(m['inertia_only']-m['old']).item(),
                interaction=np.mean(m['nominal_both']-m['backlash_only']-m['inertia_only']+m['old']).item())
        worst=max((r for r in records if r.get('metrics') and r['group']==group and r['scenario'] in scopes and r['scenario']!='old'),
                  key=lambda r:r['metrics']['tau_peak_Nm'])
        result[group]=dict(n=len(cases),same_plant_controller_pair=comparison,gear_effect_on_active_controller=effects,
                           nominal_factorial_difference=factorial,worst_actual_peak=worst)
    fine=[]
    for r in records:
        if r['step_factor']!=2:continue
        o=rows[r['case'],r['role'],r['scenario'],1]
        bm,cm=o['metrics'],r['metrics']
        peak=100*abs(cm['tau_peak_Nm']-bm['tau_peak_Nm'])/max(bm['tau_peak_Nm'],1.)
        rmse=abs(cm['angle_rmse_deg']-bm['angle_rmse_deg'])
        settled=bm['tail_settled_observed']==cm['tail_settled_observed']
        fine.append(dict(case=r['case'],role=r['role'],scene=r['scenario'],absolute_peak_change_percent=peak,
                         absolute_rmse_change_deg=rmse,tail_settled_flag_unchanged=settled,
                         pass_project_screen=bool(peak<=1. and rmse<=.001 and settled)))
    return dict(status='COMPLETE_OBSERVED_TASK_CLOSED_LOOP_GEAR_SENSITIVITY',cohorts=result,
                inner_RK4_comparison=fine,step_refinement_finite_probe_pass=all(x['pass_project_screen'] for x in fine),G4_pass=False)


def progress(path,v):
    pending=path.with_suffix('.tmp')
    pending.write_text(__import__('json').dumps(v,indent=2),encoding='utf-8')
    pending.replace(path)


def main(tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    folder=WORK/tag
    receipt=read(WORK/'build/build_receipt.json')
    assert len(receipt['new_models'])==2 and all(v['exit_code']==0 for v in receipt['new_models'])
    assert all(sha(p['path'])==p['sha256'] for p in receipt['original_sources'])
    exes={m['role']:m['exe'] for m in receipt['new_models']}
    book=base_sources()
    values=models()
    # Prospective logging of the full scope before the first altered trajectory.
    expected=4*2+96*4+16*2+4*2
    planned_bytes=expected*BYTES
    from g4_native_storage_plan_v3 import footprint
    sizes=footprint(W34)
    budget=read(W34/'g4/evidence_v3/native_staggered_pilot_budget_20261118aa.json')
    native_left=budget['estimated_additional_static_bytes'] # includes already finished jobs; conservative
    total=sizes['rounded_4KiB_bytes']+planned_bytes+native_left+budget['formal_trajectory_planning_floor_bytes']
    assert total+GIB<30*GIB and shutil.disk_usage('E:/').free>30*GIB
    folder.mkdir();(folder/'raw').mkdir()
    plan=dict(schema='B_G4_OBSERVED_TASK_MECHANICAL_SENSITIVITY_PROTOCOL_V1',utc=utc(),design=src(GEAR),
        observed_tasks=src(REUSE),protected_g1_entry=src(CONTROL),source=src(Path(__file__)),
        build_receipt=src(WORK/'build/build_receipt.json'),phases=values,zero_input_equivalence_cases=list(PROBES),
        both_controllers_nominal_joint_model_on_96=True,risk_active_2x2_96=True,
        worst_gap_both_controllers_on_stress16=True,refinement_probes=list(PROBES),expected_trajectories=expected,
        no_new_random_or_stress_units=True,never_calibrate_or_retune_from_observations=True,
        extra_inertia_condition='Full geometric blank only if absent from old equivalent parameters; not measured swap-in delta.',
        backlash_law='Unilateral passive Kelvin-Voigt contact in load-side relative angle, no tensile flank, no lumped restitution.',
        max_expected_new_trace_bytes=planned_bytes,projected_G34_bytes_before_remaining_losses=total,G4_pass=False)
    save(folder/'study_protocol.json',plan)
    journal=folder/'case_receipts.jsonl'
    records=[]
    def record(*arg,**kw):
        row=run_cell(values,folder,exes,*arg,**kw)
        import json
        with journal.open('a',encoding='utf-8',newline='\n') as f:f.write(json.dumps(row,ensure_ascii=False,allow_nan=False)+'\n')
        records.append(row)
        if 'failure' in row:
            progress(folder/'live.json',dict(status='FAILED_WITH_RETAINED_TRACES',completed=len(records),last=f"{row['case']} {row['scenario']}"))
            return False
        if len(records)%12==0:
            print('GEAR_DYNAMIC_REPLAY',len(records),'/',expected,row['case'],row['scenario'],flush=True)
        progress(folder/'live.json',dict(status='RUNNING',completed=len(records),total=expected,last=f"{row['case']} {row['scenario']}"))
        return True
    for case in PROBES:
        d=book[case];payload=bind(d)
        for role in ('window','risk'):
            if not record(d,*payload,role,'old',compare_old=True):
                save(REPORTS/(tag+'.json'),reduce(book,records));raise SystemExit(1)
    for case,d in sorted(book.items()):
        payload=bind(d)
        ran=[('risk',s) for s in ('backlash_only','inertia_only','nominal_both')]+[('window','nominal_both')]
        if d['group']=='stress':ran += [('risk','worst_gap_both'),('window','worst_gap_both')]
        for role,s in ran:
            if not record(d,*payload,role,s):
                save(REPORTS/(tag+'.json'),reduce(book,records));raise SystemExit(1)
        if case in PROBES:
            for role in ('risk','window'):
                scene='worst_gap_both' if d['group']=='stress' else 'nominal_both'
                if not record(d,*payload,role,scene,factor=2):
                    save(REPORTS/(tag+'.json'),reduce(book,records));raise SystemExit(1)
    assert len(records)==expected
    summary=reduce(book,records)
    summary.update(utc=utc(),study_protocol=src(folder/'study_protocol.json'),cases_ledger=src(journal),
                   compiled_native_trajectories=len(records),legacy_raw_outputs_already_frozen=True,
                   true_held_profiles_and_active_controller_inputs_unchanged=True,physical_G4_gate_released=False)
    out=REPORTS/(tag+'.json')
    save(out,summary)
    progress(folder/'live.json',dict(status='COMPLETE_SENSITIVITY_ONLY',completed=len(records),report=str(out)))
    guard()
    print('GEAR_DYNAMIC_CAMPAIGN_FINISHED',len(records),out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',required=True)
    main(p.parse_args().tag)
