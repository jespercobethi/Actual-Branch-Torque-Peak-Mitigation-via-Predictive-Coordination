"""Repeat the 20 C rated point with less q current and the unchanged 380 V check."""
import argparse
import importlib
import math
from pathlib import Path
import re
import shutil
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import W34, guard, read, utc
from h22_initial_protocol_v1 import H
import h22_rotational_rating_stage_v1 as rot
from h22_rated_acceptance_v2 import check_saved_decimal, REFINED_PLAN, FIRST
from g4_collect_native_queue_v3 import difference
from g4_native_queue_runner_v3 import (CONTROL,GIB,available_to_start,
    check_sources,live_resources,previous_attempt,source,write_new)
from g4_native_storage_plan_v3 import footprint

PARENT_STEM='h22_rated_1160_q102_20261119i'
FAILED=H/(PARENT_STEM+'_h22_cold_m1_coarse_rated_readback.json')
HOT=H/(PARENT_STEM+'_h22_hot_m1_coarse_rated_readback.json')
HOT_FINE=H/(PARENT_STEM+'_h22_hot_m1_fine_rated_readback.json')
HOT_TIME=H/(PARENT_STEM+'_h22_hot_m1_fine_paired_gate.json')
NEW=H/'h22_cold_q94_voltage_recovery_view_20261119u.json'
Q_COLD_NEW=94


def verify_artifacts(record):
    c=record['case']
    check_sources([c[k] for k in ('raw_waveform','native_axes','native_project','worker_result','watchdog_result')])
    assert record['setup_readback']['rpm']==c['rpm']==1160


def prepare():
    guard()
    parent=read(REFINED_PLAN)
    check_sources(parent['source_manifest'])
    summary=H/(PARENT_STEM+'_rating_stage_summary.json')
    s=read(summary)
    assert s['plan']==source(REFINED_PLAN) and not s['finite_electromagnetic_rating_pass']
    cold,hot,hot_fine=[read(p) for p in (FAILED,HOT,HOT_FINE)]
    for row in (cold,hot,hot_fine):verify_artifacts(row)
    assert not cold['conditional_22kW_point_on_charged_shaft_screen']
    assert [key for key,v in cold['numerical_work_point_checks'].items() if not v]==[
        'minimum_dc_bus_and_8pct_modulation_headroom']
    assert hot['conditional_22kW_point_on_charged_shaft_screen'] and hot_fine['conditional_22kW_point_on_charged_shaft_screen']
    assert read(HOT_TIME)['converged']
    old_high=read(FIRST)['original_Q108_result']
    verify_artifacts(old_high)
    assert all((row['case']['id_A'],row['case']['iq_A'])==(-52,102) for row in (cold,hot,hot_fine))
    assert cold['case']['temperature_C']==20 and hot['case']['temperature_C']==hot_fine['case']['temperature_C']==120
    assert (old_high['case']['id_A'],old_high['case']['iq_A'],old_high['case']['temperature_C'])==(-52,108,120)
    cfg=read(parent['h22_target']['path'])
    limits=cfg['high_power_variant']
    assert cfg['rated_output_W']==22000 and cfg['mechanical_rpm']==1160
    assert (limits['minimum_DC_for_this_design_screen_V'],limits['nominal_DC_V'],
            limits['phase_peak_A_cap'],limits['usable_modulation_fraction_of_Vdc_over_sqrt3'],
            limits['assumed_unmodelled_phase_end_leakage_H_max'])==(380,400,150,.92,.0003)
    assert cfg['raw_shaft_screen']['mechanical_assumption_W']==130
    pkey='conservative_conditional_shaft_W'; vkey='required_minimum_DC_for_declared_fraction_V'
    hc=hot['test_conditions']; line=old_high['test_conditions']; before=cold['test_conditions']
    vp=(line[vkey]-hc[vkey])/6
    pp=(line[pkey]-hc[pkey])/6
    proxies={pkey:before[pkey]+(Q_COLD_NEW-102)*pp, vkey:before[vkey]+(Q_COLD_NEW-102)*vp}
    assert proxies[pkey]>23000 and proxies[vkey]<377
    jobs=[]
    for resolution in ('coarse','fine'):
        j,=[d for d in parent['jobs'] if d['group']=='h22_cold_m1_'+resolution]
        p=read(j['params']['path'])
        assert p['temperature_C']==20 and p['points']==[dict(id_A=-52,iq_A=102,rpm=1160)]
        name='h22_v20_cold_m1_'+resolution+'_q94_20261119u'
        dest=H/('job_'+name+'.json')
        write_new(dest,dict(p,label=name,points=[dict(id_A=-52,iq_A=Q_COLD_NEW,rpm=1160)]))
        jobs.append(dict(j,group='h22_cold94_'+resolution,label=name,params=source(dest),
            native_result=str(H/'rotating'/name/'worker_result.json'),
            watchdog_result=str(H/'control_rotating'/name/'watchdog_result.json')))
    write_new(NEW,dict(parent,utc=utc(),jobs=jobs,groups={r['group']:1 for r in jobs},
        selected_current_dq_A=[-52,Q_COLD_NEW],
        voltage_recovery_scope='20 C cold witness. Hot 120 C stays Id=-52, Iq=102 and is not replayed.',
        source_manifest=parent['source_manifest']+[source(p) for p in (
           REFINED_PLAN,FAILED,HOT,HOT_FINE,HOT_TIME,FIRST,summary,Path(__file__))],
        prior_cold_failure_retained=source(FAILED),h22_target=parent['h22_target'],
        classical_cold_candidate_planning_proxy=proxies,
        proxy_from_hot_finite_differences_only_not_a_cold_certificate=True,
        original_voltage_and_mechanical_targets_intact=True,real_continuous_rating_pass=False,G4_pass=False))
    guard()
    print('H22_COLD_Q94_SOURCE_AND_POINTS_FROZEN',NEW,proxies,flush=True)


def run_cases(tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    manifest=read(NEW);check_sources(manifest['source_manifest'])
    policy=read(manifest['h22_target']['path'])
    fixed=importlib.import_module(rot.RUNNER.stem)
    rot.check_saved=check_saved_decimal
    captures=[]
    stop=None
    for job in manifest['jobs']:
        role=job['group']
        rc,_=previous_attempt(job);assert rc in ('COMPLETED','PENDING'),rc
        if rc=='PENDING':
            res=live_resources();why,_=available_to_start(res,res,[])
            if why:
                stop=f'{role}: {why}'
                break
            assert footprint(H)['rounded_4KiB_bytes']+.25*GIB<=2*GIB
            assert shutil.disk_usage('E:/').free>30*GIB
            fixed.run(NEW,tag+'_'+role,[role],workers=1,max_new=1)
        a=rot.read_case(job,policy)
        verify_artifacts(a)
        assert (a['case']['temperature_C'],a['case']['id_A'],a['case']['iq_A'])==(20,-52,Q_COLD_NEW)
        w=a['test_conditions']
        receipt=H/(tag+'_'+role+'_rated_readback.json')
        write_new(receipt,a)
        captures.append(dict(group=role,data=source(receipt),measured=w,gate=a['numerical_work_point_checks']))
        print('H22_COLD_Q94_WITNESS',role,w['conservative_conditional_shaft_W'],
              w['required_minimum_DC_for_declared_fraction_V'],
              a['conditional_22kW_point_on_charged_shaft_screen'],flush=True)
        if not a['conditional_22kW_point_on_charged_shaft_screen']:
            stop=f'{role}: unchanged numerical power/voltage/field gate not passed'
            break
    pair=None
    if len(captures)==2 and not stop:
        rows=[read(r['data']['path'])['case'] for r in captures]
        assert rows[0]['time_step_s']==2*rows[1]['time_step_s']
        pair=difference(*rows)
        if not pair['converged']:stop='20 C time refinement did not pass'
    ready=len(captures)==2 and pair is not None and pair['converged'] and stop is None
    jf=H/(tag+'_cold_voltage_disposition.json')
    grounds=dict(old_failed_102_are_preserved=source(FAILED),
                  hot_120_C_q102_previous_independent_witness=source(HOT_FINE),
                  hot_120_C_old_timestep=source(HOT_TIME))
    write_new(jf,dict(schema='B_H22_COLD_VOLTAGE_RECOVERY_V1',utc=utc(),manifest=source(NEW),
        source_reused_unchanged=grounds,operating_point_evidence=captures,
        time_refinement=pair,cold_voltage_issue_resolved_at_20C_native_M1=bool(ready),
        whole_motor_or_housing_frozen=False,thermal_and_spatial_end_to_end_require_own_evidence=True,
        real_continuous_rating_pass=False,G4_pass=False,stop_reason=stop))
    guard()
    print('H22_COLD_VOLTAGE_RECOVERY_RESULT',ready,jf,flush=True)
    if not ready:raise SystemExit(1)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--prepare',action='store_true');ap.add_argument('--run-tag')
    a=ap.parse_args()
    if a.prepare:prepare()
    if a.run_tag:run_cases(a.run_tag)
