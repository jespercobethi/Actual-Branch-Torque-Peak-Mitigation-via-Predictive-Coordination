"""Refine the observed mechanical-sensitivity failures without changing the controller or gates."""
import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np

from gear_closed_loop_campaign_v1 import (
    BYTES, GIB, HERE, REPORTS, WORK, W34, base_sources, bind, guard, mechanics,
    models, read, read_trace, run_cell, save, sha, src, utc,
)
from g4_native_storage_plan_v3 import footprint
from g4_native_queue_runner_v3 import previous_attempt

SOURCE_REPORT=REPORTS/'gear_closed_loop_20261119w.json'
ORIG=WORK/'gear_closed_loop_20261119w'


def digest_ok(ref): return sha(ref['path'])==ref['sha256']


def near_peak(book, index):
    d=book['V026']
    b, _, sc, _=bind(d)
    states, _, _, _, flags=read_trace(Path(index['V026','risk','nominal_both',1]['binary']['path']))
    half,jb,jm=flags
    tau,delta,rate,_=mechanics(states,b['true'],half)
    i,j=np.unravel_index(abs(tau).argmax(),tau.shape)
    on=np.sign(delta[:,j])*(abs(delta[:,j])>half)
    entered=np.flatnonzero((on[1:]!=on[:-1])&(on[1:]!=0))+1
    before=entered[entered<=i]
    events=np.asarray(sc['events'],float).ravel()
    k=int(before[-1]) if len(before) else None
    old=d['old']['risk']['metrics']['tau_peak_Nm']
    return dict(case='V026',side=str(int(on[i])),old_peak_Nm=old,new_peak_Nm=float(abs(tau[i,j])),
        peak_increase_percent=float(100*(abs(tau[i,j])/old-1)),peak_branch_one_based=int(j+1),
        peak_time_s=float(b['t'][i]),last_contact_geometric_entry_s=float(b['t'][k]) if k is not None else None,
        peak_delay_from_last_entry_s=float(b['t'][i]-b['t'][k]) if k is not None else None,
        relative_closing_speed_at_entry_deg_s=float(on[k]*np.rad2deg(rate[k,j])) if k is not None else None,
        nearest_frozen_event_s=float(events[np.argmin(abs(events-b['t'][i]))]),
        entering_mesh_is_a_model_event_not_a_measured_impact=True)


def main(tag):
    guard()
    final=read(SOURCE_REPORT)
    assert final['compiled_native_trajectories']==432 and not final['G4_pass']
    assert digest_ok(final['study_protocol']) and digest_ok(final['cases_ledger'])
    journal=Path(final['cases_ledger']['path'])
    index={}
    for line in journal.read_text(encoding='utf-8').splitlines():
        d=json.loads(line)
        key=(d['case'],d['role'],d['scenario'],d['step_factor'])
        assert key not in index and d['closed_loop_job_exit_code']==0
        index[key]=d
    book=base_sources()
    found=models()
    scope=read(ORIG/'study_protocol.json')
    assert {key:list(v) for key,v in found.items()}==scope['phases']
    setup={}
    for scene in ('nominal_both','worst_gap_both'):
        a=final['cohorts']['stress']['same_plant_controller_pair'][scene]
        s=a['violated_tasks']
        names=sorted(set(s['capacity_share_RMS_harm_at_most_5']+s['reverse_extra_duration_at_most_10ms']))
        assert names and all(c.startswith('S') for c in names)
        setup[scene]=names
    tasks=[(c,role,scene) for scene,names in setup.items() for c in names for role in ('window','risk')]
    tasks.extend([('V026','risk','nominal_both'),('V026','risk','backlash_only'),('V026','risk','inertia_only')])
    missing=[v for v in tasks if (*v,2) not in index]
    expected_bytes=len(missing)*BYTES
    e=W34/'g4/evidence_v3'
    budget=read(e/'native_staggered_pilot_budget_20261118aa.json')
    p=read(e/'native_staggered_memory_recovery_view_20261119q.json')
    remaining=sum(previous_attempt(job)[0]!='COMPLETED' for job in p['jobs'])
    per=max(c['rounded_4KiB_bytes'] for c in budget['observed_static_chunks'])
    seen=footprint(W34)['rounded_4KiB_bytes']
    assert seen+expected_bytes+math.ceil(1.25*per*remaining)+budget['formal_trajectory_planning_floor_bytes']+GIB<30*GIB
    folder=WORK/tag
    folder.mkdir();(folder/'raw').mkdir()
    save(folder/'registered_probes.json',dict(utc=utc(),source_report=src(SOURCE_REPORT),exact_old_model_flags=scope['phases'],
         target_cases=setup,fully_paired_refinement_rows=len(tasks),scheduled_new_rows=len(missing),size_bytes=expected_bytes,
         criterion_only_for_operations='report same-task result sensitivity when 0.1 ms physical step is split in two',
         no_model_or_controller_selection_from_refinement=True,formal_G4=False))
    build=read(WORK/'build/build_receipt.json')
    exes={r['role']:r['exe'] for r in build['new_models']}
    for c,role,scene in tasks:
        if (c,role,scene,2) in index:
            old=index[c,role,scene,2]
            assert digest_ok(old['binary']) and digest_ok(old['log'])
            continue
        d=book[c]; payload=bind(d)
        rec=run_cell(found,folder,exes,d,*payload,role,scene,factor=2)
        with (folder/'actual_probes.jsonl').open('a',encoding='utf-8',newline='\n') as stream:
            stream.write(json.dumps(rec,ensure_ascii=False,allow_nan=False)+'\n')
        assert 'failure' not in rec
        index[c,role,scene,2]=rec
    shifts=[]
    for c,role,scene in tasks:
        coarse,fine=[index[c,role,scene,n]['metrics'] for n in (1,2)]
        shifts.append(dict(case=c,role=role,scene=scene,peak_change_Nm=fine['tau_peak_Nm']-coarse['tau_peak_Nm'],
            rmse_change_deg=fine['angle_rmse_deg']-coarse['angle_rmse_deg'],
            reverse_change_s=fine['reverse_duration_s']-coarse['reverse_duration_s'],
            share_change_Nm=fine['capacity_share_rms_Nm']-coarse['capacity_share_rms_Nm'],
            original_tail_settling=coarse['tail_settled_observed'],refined_tail_settling=fine['tail_settled_observed']))
    bad={}
    for scene,ids in setup.items():
        bad[scene]={}
        for c in ids:
            x,y=[index[c,role,scene,2]['metrics'] for role in ('window','risk')]
            share=100*(y['capacity_share_rms_Nm']/x['capacity_share_rms_Nm']-1)
            rev=y['reverse_duration_s']-x['reverse_duration_s']
            bad[scene][c]=dict(capacity_sharing_rms_harm_percent=share,reverse_duration_increase_s=rev,
                              share_gate_violated=share>5.+1e-8,reverse_gate_violated=rev>.01+1e-12)
    focus=near_peak(book,index)
    focus['refined_combined_peak_Nm']=index['V026','risk','nominal_both',2]['metrics']['tau_peak_Nm']
    output=REPORTS/(tag+'.json')
    save(output,dict(schema='B_G4_OBSERVED_MECHANICAL_FAILURE_REFINEMENT_V1',utc=utc(),source=src(SOURCE_REPORT),
        refined_case_cells=[index[c,role,scene,2] for c,role,scene in tasks],paired_differences=shifts,
        refined_stress_failure_gates=bad,same_peak_locus=focus,all_modified_model_and_resource_inputs_fixed=True,
        target_cases_selected_after_observing_outcomes=True,new_independent_validation_units=0,G4_pass=False))
    guard()
    print('GEAR_FAILURE_REFINEMENT_DONE',len(tasks),len(missing),output,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tag',required=True)
    a=p.parse_args()
    assert a.tag.isascii() and a.tag.replace('_','').isalnum()
    main(a.tag)
