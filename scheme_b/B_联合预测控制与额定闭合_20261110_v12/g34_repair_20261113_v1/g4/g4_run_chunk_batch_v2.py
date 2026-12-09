"""Run at most two independent single-core block watchdogs; no failed retry."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import W34,E34,read,write,sha,guard,event,utc
HERE=Path(__file__).resolve().parent


def main(manifest_file):
    guard();manifest=read(manifest_file);label=manifest['label'];jobs=[Path(p) for p in manifest['jobs']]
    assert manifest['max_workers']<=2 and all(len(read(p)['points'])<=8 for p in jobs)
    folder=W34/'g4/batch_control_v2'/label;folder.mkdir(parents=True,exist_ok=False)
    queue=list(jobs);active=[];rows=[];failed=False
    while queue or active:
        while queue and len(active)<manifest['max_workers'] and not failed:
            job=queue.pop(0);j=read(job);log=folder/(j['label']+'.log');stream=log.open('xb')
            command=[sys.executable,'-B','-X','utf8',str(HERE/'g4_chunk_watchdog_v2.py'),'--job',str(job)]
            child=subprocess.Popen(command,stdout=stream,stderr=subprocess.STDOUT,env=dict(os.environ))
            active.append(dict(job=job,process=child,stream=stream,log=log,start=time.monotonic(),label=j['label']))
            event(label,'CHUNK_STARTED',job=j['label'],pid=child.pid)
        time.sleep(5)
        for item in list(active):
            code=item['process'].poll()
            if code is None:continue
            item['stream'].close();active.remove(item)
            row=dict(job=str(item['job']),label=item['label'],actual_exit_code=code,elapsed_s=time.monotonic()-item['start'],
                     log=str(item['log']),log_sha256=sha(item['log']))
            rows.append(row)
            if code!=0:failed=True
            write(folder/'batch_partial.json',dict(utc=utc(),rows=rows,pending=[str(p) for p in queue],active=[i['label'] for i in active],failed=failed))
            event(label,'CHUNK_FINISHED',job=item['label'],actual_exit_code=code,completed=len(rows),planned=len(jobs))
        if failed and not active:break
    report=dict(utc=utc(),status='COMPLETE_ALL_CHUNKS' if not failed and not queue else 'STOPPED_AFTER_FAILURE_NO_RETRY',
                manifest=str(manifest_file),manifest_sha256=sha(manifest_file),rows=rows,pending=[str(p) for p in queue],
                maximum_workers=manifest['max_workers'],G4_pass=False)
    write(folder/'batch_result.json',report);guard()
    event(label,'BATCH_FINISHED',status=report['status'],completed=len(rows),planned=len(jobs))
    if report['status']!='COMPLETE_ALL_CHUNKS':raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);a=p.parse_args();main(Path(a.manifest))
