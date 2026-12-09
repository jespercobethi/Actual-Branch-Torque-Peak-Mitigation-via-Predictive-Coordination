"""Repeat the exact 94 A field tests from a saved cold geometry; preserve both startup failures."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from h22_initial_protocol_v1 import edit
from h22_cold_q94_native_restart_v1 import RETRY
import h22_cold_voltage_recovery_v1 as cold
from g4_native_queue_runner_v3 import CONTROL,check_sources,previous_attempt,source,write_new

CLONE=cold.H/'h22_cold_q94_geometry_only_view_20261119aa.json'


def prepare():
    guard()
    frozen=read(RETRY)
    check_sources(frozen['source_manifest'])
    j0,j1=frozen['jobs'];assert previous_attempt(j1)[0]=='PENDING'
    assert previous_attempt(j0)[0]=='FAILED_PRIOR_WATCHDOG'
    old=read(j0['watchdog_result'])
    assert 'STAGE_RPC_HARD_TIMEOUT' in old['hard_timeout_or_memory_stop'] and 'BUILD_START' in old['hard_timeout_or_memory_stop']
    assert not Path(j0['native_result']).exists() and all(s['completed']==0 for s in old['samples'])
    log=Path(old['log'])
    assert 'Project '+j0['label']+' has been created' in log.read_text(encoding='utf-8')
    failure=CONTROL/'h22_cold_q94_rst_20261119x_h22_cold94_coarse'/f"{j0['label']}_attempt.json"
    assert read(failure)['actual_exit_code']==1
    wd=HERE/'h22_cold_copy_watchdog_v1.py'
    new=edit(HERE/'h22_rotating_watchdog_v1.py',wd,[
       ("worker=HERE/'h22_rotating_worker_v1.py'","worker=HERE/'h22_cold_existing_project_open_v1.py'"),
       ("limit=360 if stage=='BUILD_START'","limit=150 if stage=='BUILD_START'")])
    jobs=[]
    for j in frozen['jobs']:
        label=j['label'].replace('_startupretry_20261119x','_savedcopy_20261119aa')
        p=cold.H/('job_'+label+'.json')
        settings=read(j['params']['path'])
        assert settings['points']==[dict(id_A=-52,iq_A=94,rpm=1160)] and settings['temperature_C']==20
        write_new(p,dict(settings,label=label))
        jobs.append(dict(j,label=label,params=source(p),watchdog=new,
            native_result=str(cold.H/'rotating'/label/'worker_result.json'),
            watchdog_result=str(cold.H/'control_rotating'/label/'watchdog_result.json')))
    parent_q102=read(cold.FAILED)['case']['native_project']
    check_sources([parent_q102])
    write_new(CLONE,dict(frozen,utc=utc(),jobs=jobs,temperature_20C_geometry_source=parent_q102,
        no_prior_solution_cache_reused=True,reopening_attempt_after_two_native_construction_failures=True,
        source_manifest=frozen['source_manifest']+[source(p) for p in (RETRY,Path(__file__),
            HERE/'h22_cold_existing_project_open_v1.py',failure,j0['watchdog_result'],log)]+[new,parent_q102]))
    guard()
    print('H22_COLD_20C_INDEPENDENT_GEOMETRY_COPY_PLANNED',CLONE,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--prepare',action='store_true');p.add_argument('--run-tag');p.add_argument('--assemble-tag')
    a=p.parse_args()
    if a.prepare:prepare()
    if a.run_tag:
        cold.NEW=CLONE
        cold.run_cases(a.run_tag)
    if a.assemble_tag:
        import h22_cold_recovery_report_v1 as r
        r.NEW=CLONE
        r.summarize(cold.H/(a.assemble_tag+'_cold_voltage_disposition.json'),
                    cold.H/'h22_current_endpoints_after_cold_recovery_20261119aa.json')
