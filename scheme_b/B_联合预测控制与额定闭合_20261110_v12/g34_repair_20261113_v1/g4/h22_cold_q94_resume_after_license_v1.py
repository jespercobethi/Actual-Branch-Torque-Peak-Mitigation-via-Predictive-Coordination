"""Retain a fresh, physics-identical q94 replay request until the normal license is restored."""
import argparse
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_native_queue_runner_v3 import CONTROL,check_sources,live_resources,available_to_start,source,write_new
import h22_cold_voltage_recovery_v1 as cold

REG=cold.H/'h22_cold_q94_resume_after_license_view_20261119ad.json'
CHECK=cold.H/'cold_validation_only_20261119ab'
CO=cold.H/'h22_cold_old_waveform_perphase_rl_interval_bound_20261119z.json'
HO=cold.H/'h22_q102_hot_fine_waveform_perphase_rl_interval_20261119ac.json'


def seal():
    guard()
    previous=read(cold.NEW)
    check_sources(previous['source_manifest'])
    pm=read(CHECK/'launch_receipt.json')
    assert pm['pid_seen_exit'] and pm['actual_exit_code']==103 and pm['validated_only_not_an_H22_result']
    messages=(CHECK/'validation.log').read_text(encoding='utf-8-sig')
    assert 'The desired vendor daemon is down' in messages and 'elec_solve_2d' in messages
    currents=[]
    for j in previous['jobs']:
        src=read(j['params']['path'])
        assert src['temperature_C']==20 and src['points']==[dict(id_A=-52,iq_A=94,rpm=1160)]
        label=j['label'].replace('_20261119u','_licensed_20261119ad')
        assert label!=j['label']
        dest=cold.H/('job_'+label+'.json')
        write_new(dest,dict(src,label=label))
        currents.append(dict(j,label=label,params=source(dest),
            native_result=str(cold.H/'rotating'/label/'worker_result.json'),
            watchdog_result=str(cold.H/'control_rotating'/label/'watchdog_result.json')))
    diagnostics=[source(p) for p in (CHECK/'launch_receipt.json',CHECK/'validation.log',CO,HO)]
    write_new(REG,dict(previous,utc=utc(),jobs=currents,
        source_manifest=previous['source_manifest']+diagnostics+[source(Path(__file__)),source(cold.NEW)],
        authorized_license_recovery_required_before_dispatch=True,
        preserves_saved_model_and_voltage_and_current_thresholds=True,already_executed=False))
    cold_result,hot_result=read(CO),read(HO)
    for v in (cold_result,hot_result):
        check_sources(v['source_files'])
        assert v['model_voltage_guidance_under_380_V'] and v['corner_count']==64
        assert v['old_conditional_shaft_W']>=22000 and not v['real_continuous_rating_pass']
    def convert(x,T):
        return dict(T_C=T,phase_peak_dq_request_A=[-52,102],rpm=1160,
            original_conditional_shaft_W=x['old_conditional_shaft_W'],
            original_triangle_required_bus_V=x['old_triangle_required_bus_V'],
            sampled_wave_voltage_RL_box_bound_bus_V=x['cold_bus_required_under_stated_model_V'],
            voltage_margin_at_380_V=380-x['cold_bus_required_under_stated_model_V'])
    target=cold.H/'h22_cold_voltage_380V_conditional_endpoints_20261119ad.json'
    write_new(target,dict(schema='B_H22_TWO_WAVEFORM_COLD_VOLTAGE_TECHNICAL_DISPOSITION_V1',utc=utc(),
        source_records=diagnostics+[source(REG)],same_380V_target=True,modulation_reserve_percent=8,
        cold_waveform=convert(cold_result,20),hot_waveform=convert(hot_result,120),
        alternative_check='Phase-specific geometric resistance to plus 10 percent and end leakage 0 to 0.30mH. '
          'Fixed sinusoidal current and piecewise-linear native induced voltage; projection for the balanced drive. '
          '64 corners plus intersample bound; not a PWM/inverter or full temperature sweep.',
        original_preregistered_cold_failure_stays_failed=True,
        q94_coarse_and_fine_not_solved_under_original_gate=True,apart_from_native_thermal_spatial_joint_validation=True,
        raw_simulation_model_not_modified=True,actual_native_license_failure=True,
        need_existing_valid_local_vendor_daemon_before_native_resume=True,
        real_continuous_rating_pass=False,G4_pass=False))
    guard()
    print('H22_EXISTING_COLD_HOT_VOLTAGE_BOUND_TWO_ENDPOINTS_SEALED',target,REG,flush=True)


def licensed_start(tag):
    guard()
    assert re.fullmatch('[A-Za-z0-9_]+',tag)
    res=live_resources();why,_=available_to_start(res,res,[])
    if why:raise SystemExit(why)
    locked=CONTROL/'pause.native_queue'
    assert not locked.exists()
    import psutil
    if not any((v.info.get('name') or '').casefold()=='ansyslmd.exe' for v in psutil.process_iter(['name'])):
        raise SystemExit('The existing Ansys vendor daemon is not running; no launch.')
    cold.NEW=REG
    cold.run_cases(tag)
    import h22_cold_recovery_report_v1 as report
    report.NEW=REG
    report.summarize(cold.H/(tag+'_cold_voltage_disposition.json'),
                     cold.H/(tag+'_drive_endpoint_comparison.json'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--seal',action='store_true');p.add_argument('--licensed-run-tag')
    a=p.parse_args()
    if a.seal:seal()
    if a.licensed_run_tag:licensed_start(a.licensed_run_tag)
