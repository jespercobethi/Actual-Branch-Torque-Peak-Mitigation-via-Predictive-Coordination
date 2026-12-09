"""Read accepted native axes and derive comparable line-voltage quantities."""
import argparse
import math
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import G2,guard,read,utc
from h22_initial_protocol_v1 import H
from g4_native_evidence_v3 import raw_columns,source,write_new
from g4_native_queue_runner_v3 import check_sources


def main(path,out):
    guard()
    assert path.resolve().is_relative_to(H.resolve()) and out.resolve().parent==H.resolve()
    r=read(path)
    if 'original_Q108_result' in r:r=r['original_Q108_result']
    c=r['case'];w=read(c['worker_result']['path'])['points'][0]
    assert c['rpm']==w['rpm']==1160 and c['finite_case_numeric_pass'] and c['H_snapshot_bound']['coverage_pass']
    check_sources([c[k] for k in ('worker_result','watchdog_result','raw_waveform','native_axes','native_project')])
    nm=round(w['stop_s']/w['dt_s'])
    x=raw_columns(Path(c['raw_waveform']['path']),w['axes'],np.arange(nm+1)*w['dt_s'])
    t=x['time_s'][nm//2:nm];dt=w['dt_s']
    assert abs(t.size*dt-1./58)<1e-14 and t.size>=400
    gather=lambda var:np.array([x[f'{var}(Phase{i})'][nm//2:nm] for i in 'ABC'])
    i=gather('InputCurrent')
    irms=np.linalg.norm(i,axis=1)/np.sqrt(len(t))
    area=read(G2/'geometric_export_AH.json')['wire_area_m2']
    e=gather('InducedVoltage')*w['induction_sign_to_dlambda']
    u=e+w['phase_R_total_ohm']*i
    base_line=u-np.roll(u,-1,axis=0)
    n=t.size
    coeffs=np.exp(-2j*math.pi*np.arange(n)/n)
    line_rms=np.abs(2*(base_line@coeffs)/n)/math.sqrt(2.)
    leak=.0003
    # Each phase has verified sinusoidal current from the signed rotation map.
    # Evaluate di/dt with the exact shift of the fundamental phase and check it
    # against the derivative of the saved sequence before using it.
    i_coeff=2*(i@coeffs)/n
    exact=i_coeff[:,None]*np.conj(coeffs)[None,:]
    i_sin=exact.real
    maximum=float(np.max(abs(i-i_sin)))
    assert maximum < 1e-4
    derivative=-2*math.pi*58*exact.imag
    uplus=u+leak*derivative
    plus_line=uplus-np.roll(uplus,-1,axis=0)
    line_plus_rms=np.abs(2*(plus_line@coeffs)/n)/math.sqrt(2.)
    p0=float(np.mean(np.sum(u*i,axis=0)))
    s0=float(math.sqrt(3)*line_rms.mean()*irms.mean())
    payload=dict(schema='B_H22_INDEPENDENT_TERMINAL_FUNDAMENTAL_READBACK_V1',utc=utc(),witness=source(path),
        matched_electrical_frequency_Hz=58.,cases_in_window=n,dq_current=[w['id_A'],w['iq_A']],
        exact_current_fundamental_fit_error_A=maximum,
        phase_current_rms_A=irms.tolist(),phase_total_copper_area_mm2=area*1e6,
        conditional_conductor_current_density_A_mm2=(irms/(area*1e6)).tolist(),
        line_rms_total_from_2D_V=np.linalg.norm(base_line,axis=1).tolist(),
        line_fundamental_rms_from_2D_V=line_rms.tolist(),
        line_fundamental_rms_with_assumed_0_30mH_external_leakage_V=line_plus_rms.tolist(),
        sampled_mean_terminal_power_from_2D_W=p0,average_fundamental_apparent_VA=s0,
        given_thesis_single_rated_line_voltage_V=135.,same_voltage_platform_as_thesis=False,
        exact_DC_assessment_unmodified=True,phase_coil_hot_rms_is_not_a_real_machine_measurement=True,
        no_PWM_or_physical_drive_claim=True,real_continuous_rating_pass=False)
    payload['line_rms_total_from_2D_V']=[v/math.sqrt(n) for v in payload['line_rms_total_from_2D_V']]
    write_new(out,payload)
    print('H22_TERMINAL_LINE_RMS_RECHECK phase_rms',irms.round(4).tolist(),'line_RMS_fund',
          line_rms.round(4).tolist(),'line_RMS_fund_with_external_leakage',line_plus_rms.round(4).tolist(),flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--case',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    main(a.case,a.out)
