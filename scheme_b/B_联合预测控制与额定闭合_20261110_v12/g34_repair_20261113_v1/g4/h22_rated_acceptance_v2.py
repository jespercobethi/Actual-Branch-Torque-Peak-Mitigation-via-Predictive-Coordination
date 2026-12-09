"""Retain the first exact solve and reduce the q current without relaxing the DC margin."""
import argparse
import inspect
import math
from decimal import Decimal
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from h22_initial_protocol_v1 import H
import h22_rotational_rating_stage_v1 as old
from g4_native_queue_runner_v3 import previous_attempt, check_sources, source, write_new
import g4_signed_second_speed_stage_v1 as saved

ORIGINAL_PLAN=old.PLAN
REFINED_PLAN=H/'h22_rotation_current102_view_20261119h.json'
FIRST=H/'h22_108A_native_readback_rounding_verified_20261119h.json'


def check_saved_decimal(job):
    # AEDT serializes time variables to a finite decimal representation. Accept
    # only representational rounding (not a different integration step), and
    # still assert all of the native time samples in the separate field reader.
    content=inspect.getsource(saved.check_saved)
    match="    assert numeric_units(setup,'TimeStep','s')==dt and numeric_units(setup,'StopTime','s')==stop"
    assert content.count(match)==1
    content=content.replace(match,
      "    time_rounding=[]\n"
      "    for key,requested in (('TimeStep',dt),('StopTime',stop)):\n"
      "        v=native_setting(setup,key); assert v.endswith('s')\n"
      "        displayed=Decimal(v[:-1]); exact=Decimal(str(requested))\n"
      "        last_place=Decimal(1).scaleb(displayed.as_tuple().exponent)\n"
      "        discrepancy=abs(displayed-exact)\n"
      "        assert discrepancy<=last_place/2+Decimal(str(math.ulp(requested)))\n"
      "        assert math.isclose(float(displayed),requested,rel_tol=2e-14,abs_tol=0)\n"
      "        time_rounding.append(dict(key=key,saved_s=str(displayed),expected_s=str(exact),"
      "abs_delta_s=float(discrepancy)))")
    content=content.replace('original_motion_and_current_axes_checked=True)',
                            'original_motion_and_current_axes_checked=True,exact_decimal_time_readback=time_rounding)')
    ns=dict(saved.__dict__,Decimal=Decimal)
    exec(compile(content,'<h22 native file 1160 rpm saved setting audit>','exec'),ns)
    return ns['check_saved'](job)


def audit_original_and_prepare():
    guard()
    original=read(ORIGINAL_PLAN)
    t=read(original['h22_target']['path'])
    check_sources(original['source_manifest'])
    assert original['selected_current_dq_A']==[-52,108]
    j=original['jobs'][0]
    state,rr=previous_attempt(j)
    assert state=='COMPLETED'
    old.check_saved=check_saved_decimal
    result=old.read_case(j,t)
    x=result['test_conditions']
    assert result['numerical_work_point_checks']['conditional_shaft_at_least_22kW'] and \
        result['numerical_work_point_checks']['field_and_saved_H_numeric']
    assert not result['numerical_work_point_checks']['minimum_dc_bus_and_8pct_modulation_headroom']
    code=HERE.parent.parent/'evidence/g34_repair_20261113_v1/h22_rated_1160_20261119c_process.json'
    assert read(code)['actual_exit_code']==1
    write_new(FIRST,dict(original_plan=source(ORIGINAL_PLAN),retained_pipeline_return=source(code),
        native_receipts=rr,description='Original native job exit0; its downstream v1 setup decimal exact equality failed. '
            'Only a sub-half-last-digit serialization difference is accepted by v2. The DC gate itself did not change.',
        original_Q108_result=result,all_native_axes_still_independently_checked=True,G4_pass=False,real_continuous_rating_pass=False))
    refined=[]
    for j0 in original['jobs']:
        label=j0['label'].replace('_20261119b','_q102_20261119h')
        assert j0['label']!=label
        p=read(j0['params']['path'])
        assert p['points']==[dict(id_A=-52,iq_A=108,rpm=1160)]
        file=H/('job_'+label+'.json')
        write_new(file,dict(p,label=label,points=[dict(id_A=-52,iq_A=102,rpm=1160)]))
        refined.append(dict(j0,label=label,params=source(file),
            native_result=str(H/'rotating'/label/'worker_result.json'),
            watchdog_result=str(H/'control_rotating'/label/'watchdog_result.json')))
    write_new(REFINED_PLAN,dict(original,utc=utc(),jobs=refined,
           source_manifest=original['source_manifest']+[source(p) for p in (ORIGINAL_PLAN,FIRST,Path(__file__),
                                                                               Path(saved.__file__),code)],
           selected_current_dq_A=[-52,102],
           indexed_selection_rule='Reduce Iq by six amperes to spend some observed positive power margin on minimum DC voltage margin; do not change the supply or pass rules.',
           Q108_previous_native_trial=source(FIRST),nominal_400V_minimum_380V_current_cap_unchanged=True,
           real_continuous_rating_pass=False,G4_pass=False))
    print('H22_ORIGINAL_ONE_HOT_ACTUAL',x['conservative_conditional_shaft_W'],x['required_minimum_DC_for_declared_fraction_V'],
          'refined trial',REFINED_PLAN,flush=True)
    guard()


def execute(tag,n):
    assert tag.isascii() and tag.replace('_','').isalnum() and 1<=n<=5
    old.check_saved=check_saved_decimal
    old.PLAN=REFINED_PLAN
    old.execute(tag,n)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--prepare',action='store_true');ap.add_argument('--run-tag')
    ap.add_argument('--maximum',type=int,default=5)
    a=ap.parse_args()
    if a.prepare:audit_original_and_prepare()
    if a.run_tag:execute(a.run_tag,a.maximum)
