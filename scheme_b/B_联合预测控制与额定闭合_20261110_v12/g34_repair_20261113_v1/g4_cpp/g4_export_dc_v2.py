"""Prepare/execute D/C MATLAB exporter after explicit RAM coordination.

V/S have no callable route here. By default writes a concrete execution plan
only; --execute starts the already-authorized D/C profile generation.
"""
from g4_cpp_common import *
import argparse,subprocess,time

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',choices=['development','calibration'],required=True)
    p.add_argument('--tag',required=True);p.add_argument('--execute',action='store_true');a=p.parse_args()
    import re
    if not re.fullmatch('[A-Za-z0-9_]+',a.tag):raise ValueError('INVALID_TAG')
    guard();protocol=D34/'g4_experiment_protocol_root_v2.json';seeds=EVIDENCE/'g4_new_seed_registration_root_v1.json'
    cfg=read(protocol);entry=next(q for q in cfg['random_seeds'] if q['stage']==a.stage)
    assert entry['count']==(32 if a.stage=='development' else 24)
    prefs=WORK/'_matlabprefs'/a.tag;prefs.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,MATLAB_PREFDIR=str(prefs),TEMP=str(WORK/'_temp'),TMP=str(WORK/'_temp'))
    command="addpath('"+str(HERE).replace('\\','/').replace("'","''")+"');g4_export_dc_v2('"+a.stage+"','"+a.tag+"');"
    matlab=Path('E:/matlab/bin/matlab.exe');log=ROOT/'logs'/(a.tag+'.matlab.log')
    if log.exists():raise FileExistsError(log)
    argv=[str(matlab),'-wait','-batch',command,'-logfile',str(log)]
    plan=dict(utc=utc(),stage=a.stage,tag=a.tag,command=argv,source=str(HERE/'g4_export_dc_v2.m'),
        source_sha256=sha(HERE/'g4_export_dc_v2.m'),protocol_sha256=sha(protocol),seed_registration_sha256=sha(seeds),
        count=entry['count'],seed_base=entry['base'],destination=str(WORK/'tasks'/(a.stage+'_'+a.tag)),
        preferences=str(prefs),environment={k:env.get(k) for k in ['TEMP','TMP','MATLAB_PREFDIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']},
        formal_V_S_generation_permitted=False,executed=a.execute,actual_exit_code=None)
    write_new(EVIDENCE/(a.tag+'_export_plan.json'),plan)
    if not a.execute:
        print('D_C_EXPORT_PLAN_PREPARED',a.stage,'count',entry['count'],'no MATLAB process started',flush=True)
    else:
        start=time.monotonic();proc=subprocess.Popen(argv,cwd=WORK,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        print('D_C_EXPORT_STARTED',a.stage,'pid',proc.pid,flush=True)
        timed_out=False
        try:stdout,_=proc.communicate(timeout=900)
        except subprocess.TimeoutExpired:
            print('D_C_EXPORT_HARD_TIMEOUT',proc.pid,flush=True);proc.kill();stdout,_=proc.communicate();timed_out=True
        stdoutpath=WORK/(a.tag+'_matlab_stdout.log');stdoutpath.write_bytes(stdout)
        receipt=dict(plan,actual_exit_code=proc.returncode,elapsed_s=time.monotonic()-start,pid=proc.pid,timed_out=timed_out,
            log=str(log),log_sha256=sha(log) if log.exists() else None,stdout=str(stdoutpath),stdout_sha256=sha(stdoutpath))
        write_new(EVIDENCE/(a.tag+'_matlab_receipt.json'),receipt)
        print(stdout.decode(errors='replace')[-5000:],flush=True)
        if timed_out or proc.returncode:raise RuntimeError('D_C_EXPORT_FAILED')
        guard()
