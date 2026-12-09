"""Independent cold voltage bound; keep the original triangle-gate rejection."""
import argparse
import itertools
import math
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard, read, utc
from g4_native_evidence_v3 import raw_columns
from h22_cold_voltage_recovery_v1 import H, FAILED, HOT_FINE, verify_artifacts, source, write_new


def main(case_path,out):
    guard()
    assert out.resolve().parent==H.resolve()
    record=read(case_path)
    verify_artifacts(record)
    c=record['case'];w=read(c['worker_result']['path'])['points'][0]
    assert (c['rpm'],c['id_A'],c['iq_A'])==(1160,-52,102) and c['temperature_C'] in (20,120)
    pf=H/'h22_target_and_admission.json'
    caps=read(pf)['high_power_variant']
    assert caps['minimum_DC_for_this_design_screen_V']==380
    assert record['numerical_work_point_checks']['conditional_shaft_at_least_22kW']
    assert record['numerical_work_point_checks']['field_and_saved_H_numeric']
    dt=w['dt_s'];N=round(w['stop_s']/dt);m=N//2
    z=raw_columns(Path(c['raw_waveform']['path']),w['axes'],np.arange(N+1)*dt)
    pick=lambda k:np.vstack([z[f'{k}(Phase{i})'][m:] for i in 'ABC'])
    t=z['time_s'][m:]
    raw_i=pick('InputCurrent')
    e=pick('InducedVoltage')*w['induction_sign_to_dlambda']
    Lmax=caps['assumed_unmodelled_phase_end_leakage_H_max']
    omega=2*math.pi*58
    base_R=w['phase_R_total_ohm']
    assert Lmax==.0003 and abs((t[-1]-t[0])*58-1.)<1e-12

    # Independent representation of the recorded prescribed current. Exact
    # sine and cosine make di/dt sign and scale determinable without a fit to
    # the measured voltage. This excludes PWM and other current transients.
    wave=omega*(t-t[0])
    X=np.vstack((np.cos(wave),np.sin(wave)))
    coeff=np.linalg.lstsq(X.T,raw_i.T,rcond=None)[0].T
    ipk=np.linalg.norm(coeff,axis=1)
    assert np.max(abs(raw_i-coeff@X))<1e-5 and ipk.max()<150
    assert abs(ipk.max()-math.hypot(c['id_A'],c['iq_A']))<1e-5
    derivative=omega*coeff@np.vstack((-np.sin(wave),np.cos(wave)))
    avg=np.dot(coeff,np.array([0,0]))
    assert np.all(avg==0) and np.max(abs(coeff.sum(axis=0)))<2e-5
    clamp=np.array([[2/3,-1/3,-1/3],[0,1/math.sqrt(3),-1/math.sqrt(3)]])
    base=np.linalg.norm(clamp@(e+base_R*raw_i),axis=0)
    assert abs(base.max()-record['test_conditions']['terminal_base_peak_V'])<1e-9

    # Allow each phase to have an independent interval. Convexity of norm
    # handles the whole parameter box from its 64 corner cases.
    cases=[]
    number=np.arange(len(t))
    policy_voltage=caps['minimum_DC_for_this_design_screen_V']*caps['usable_modulation_fraction_of_Vdc_over_sqrt3']/math.sqrt(3)
    for resistance_ends in itertools.product((1.,1.10),repeat=3):
        r=np.asarray(resistance_ends)*base_R
        for leakage_ends in itertools.product((0.,Lmax),repeat=3):
            l=np.asarray(leakage_ends)
            v=np.linalg.norm(clamp@(e+r[:,None]*(coeff@X)+l[:,None]*derivative),axis=0)
            loc=int(np.argmax(v))
            assert number[loc]==loc
            cases.append(dict(R_ratio=list(resistance_ends),L_H=list(leakage_ends),
                              peak_V=float(v[loc]),native_time_s=float(t[loc])))
    assert len(cases)==64
    worst=max(cases,key=lambda u:u['peak_V'])
    # For the explicitly named interpolation model e(t) is linear between
    # native samples, while i(t) and its derivative are sinusoidal. Bounded
    # interpolation error of the sinusoidal terms covers between-sample peaks.
    # This cannot bound the unobserved physical waveform of a real inverter.
    per_phase=(1.10*base_R+Lmax*omega)*ipk*omega**2*float(np.diff(t).max())**2/8
    sample_to_interval=math.sqrt(2/3)*float(np.linalg.norm(per_phase))
    interval_upper=worst['peak_V']+sample_to_interval
    need=interval_upper*math.sqrt(3)/caps['usable_modulation_fraction_of_Vdc_over_sqrt3']
    result=dict(schema='B_H22_ORIGINAL_ENDPOINT_R_L_BOX_VOLTAGE_V1',utc=utc(),
        source_files=[source(p) for p in (case_path,pf,Path(__file__))],
        old_preregistered_triangle_scope_unmodified=True,temperature_C=c['temperature_C'], unchanged_triangle_point_flag=record['conditional_22kW_point_on_charged_shaft_screen'],
        old_triangle_required_bus_V=record['test_conditions']['required_minimum_DC_for_declared_fraction_V'],
        old_conditional_shaft_W=record['test_conditions']['conservative_conditional_shaft_W'],
        old_conditional_shaft_Nm=record['test_conditions']['conservative_conditional_shaft_Nm'],
        per_phase_geometric_R_range_ohm=[base_R,1.10*base_R],per_phase_leakage_range_H=[0,Lmax],
        current_fit_abs_A=float(abs(raw_i-coeff@X).max()),corner_count=len(cases),corner_cases=cases,
        chosen_worst_corner=worst,between_sample_addition_for_interpolated_induced_voltage_V=sample_to_interval,
        conditional_voltage_vector_peak_bound_V=interval_upper,original_modulation_circle_limit_V=policy_voltage,
        cold_bus_required_under_stated_model_V=need,
        model_voltage_guidance_under_380_V=bool(need<=380),
        scope=('Independent voltage calculation on a selected unmodified q102 native waveform. '
               'Treat sampled induced voltage as piecewise-linear and current as the verified sinusoid. '
               'Does not recover a native q94 rerun, change triangle-gate disposition, or model PWM/drive dynamics.'),
        native_q94_pass_claim=False,real_continuous_rating_pass=False,G4_pass=False)
    write_new(out,result)
    print('H22_DQ_COLD_EXISTING_RAW_INTERVAL_BOUNDS',need,interval_upper,sample_to_interval,len(cases),flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--case',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    main(a.case,a.out)
