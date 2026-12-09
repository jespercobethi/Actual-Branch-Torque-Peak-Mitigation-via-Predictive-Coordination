"""A one-time replay of the same q94 cold points after the first AEDT startup failure."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_native_queue_runner_v3 import CONTROL,check_sources,previous_attempt,source,write_new
import h22_cold_voltage_recovery_v1 as cold

ORIGIN=cold.NEW
RETRY=cold.H/'h22_cold_q94_identical_native_restart_view_20261119x.json'


def prepare():
    guard()
    before=read(ORIGIN)
    check_sources(before['source_manifest'])
    j0,j1=before['jobs']
    crashed=CONTROL/'h22_cold_q94_20261119u_h22_cold94_coarse'/f"{j0['label']}_attempt.json"
    error=read(crashed)
    check_sources([error['output_log']])
    receipt=Path(j0['watchdog_result'])
    old=read(receipt)
    assert old['actual_exit_code']!=0 and not old['complete']
    assert 'STAGE_RPC_HARD_TIMEOUT' in old['hard_timeout_or_memory_stop'] and 'BUILD_START' in old['hard_timeout_or_memory_stop']
    assert not Path(j0['native_result']).exists() and previous_attempt(j1)[0]=='PENDING'
    assert all(s['completed']==0 for s in old['samples'])
    log=Path(old['log'])
    text=log.read_text(encoding='utf-8-sig')
    assert 'Electronics Desktop started' in text and 'Project '+j0['label']+' has been created' in text
    assert 'NATIVE_SOLVING' not in text
    jobs=[]
    for j in before['jobs']:
        label=j['label'].replace('_20261119u','_startupretry_20261119x')
        p=cold.H/('job_'+label+'.json')
        physical=read(j['params']['path'])
        assert physical['points']==[{'id_A':-52,'iq_A':94,'rpm':1160}] and physical['temperature_C']==20
        write_new(p,dict(physical,label=label))
        jobs.append(dict(j,label=label,params=source(p),
             native_result=str(cold.H/'rotating'/label/'worker_result.json'),
             watchdog_result=str(cold.H/'control_rotating'/label/'watchdog_result.json')))
    write_new(RETRY,dict(before,utc=utc(),jobs=jobs,same_numeric_case_and_settings_except_output_label=True,
        previous_launch_failed_before_fields=True,old_native_launch_evidence=[source(p) for p in (crashed,receipt,log)],
        source_manifest=before['source_manifest']+[source(p) for p in (Path(__file__),ORIGIN,crashed,receipt,log)]))
    print('H22_Q94_STARTUP_REPLAY_IDENTICAL_PLAN',RETRY,flush=True)
    guard()


def run(tag):
    cold.NEW=RETRY
    cold.run_cases(tag)


def assemble(tag):
    import h22_cold_recovery_report_v1 as report
    report.NEW=RETRY
    r=cold.H/(tag+'_cold_voltage_disposition.json')
    out=cold.H/'h22_current_endpoints_after_cold_recovery_20261119x.json'
    report.summarize(r,out)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--prepare',action='store_true');p.add_argument('--run-tag');p.add_argument('--assemble-tag')
    a=p.parse_args()
    if a.prepare:prepare()
    if a.run_tag:run(a.run_tag)
    if a.assemble_tag:assemble(a.assemble_tag)
