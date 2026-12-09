"""One identical M7 numerical job with an explicitly bounded, longer wall-clock budget."""
import argparse
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,sha,utc
from g4_native_queue_runner_v3 import WORK, check_sources,source,write_new


def main(view_path, train_path, new_view, new_train):
    guard()
    v, tr=map(read,(view_path,train_path))
    check_sources(v['source_manifest']+tr['source_manifest'])
    assert tr['required_M7_view']==source(view_path) and len(v['jobs'])==1
    j=v['jobs'][0];p=read(j['params']['path']);prior=read(j['watchdog_result']);failed=read(j['native_result'])
    assert prior['actual_exit_code']==1 and not prior['complete'] and prior['hard_timeout_or_memory_stop'] is None
    assert failed['status']=='FAILED_OR_PARTIAL_CHUNK' and not failed['points'] and failed['error']=='Owned G4 one-step budget'
    assert sha(prior['log'])==prior['log_sha256'] and prior['job_sha256']==j['params']['sha256']
    assert (p['tilt_deg'],p['temperature_C'],p['steel_mm'],p['gap_mm'],p['native_cores'])==(21,20,.75,.05,1)
    assert p['points']==[dict(id_A=0,iq_A=0,angle_deg=0)]
    assert max(s['private_bytes'] for s in prior['samples']) < 2.5*1024**3
    new_sources=[]
    for old,new,changes in (
        ('g4_chunk_worker_v2.py','g4_chunk_worker_m7_300s_v1.py',[(
         '\n        elapsed=onecore.solve_one_step(APP,setup,folder,timeout_s=120)',
         "\n        assert job['tilt_deg']==21 and job['temperature_C']==20 and len(job['points'])==1 and job['gap_mm']==.05\n"
         '        elapsed=onecore.solve_one_step(APP,setup,folder,timeout_s=300)')]),
        ('g4_chunk_watchdog_v2.py','g4_chunk_watchdog_m7_300s_v1.py',[
         ("worker=HERE/'g4_chunk_worker_v2.py'","worker=HERE/'g4_chunk_worker_m7_300s_v1.py'"),
         ("            if private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'",
          "            if isinstance(stage,tuple) and stage[0]=='BEFORE_NATIVE_ANALYZE':limit=330\n"
          "            if private>2.5*1024**3:reason='OWNED_PRIVATE_MEMORY_EXCEEDED_2P5_GIB'")])):
        old_path=HERE/old;new_path=HERE/new
        assert source(old_path) in v['source_manifest']
        text=old_path.read_text(encoding='utf-8-sig')
        for a,b in changes:
            assert text.count(a)==1
            text=text.replace(a,b)
        compile(text,str(new_path),'exec')
        if new_path.exists(): assert new_path.read_text(encoding='utf-8-sig')==text
        else:
            with new_path.open('x',encoding='utf-8',newline='\n') as f:f.write(text)
        new_sources.append(source(new_path))
    label=j['label']+'_time300_20261118x'
    params=new_view.parent/(new_view.stem+'_jobs')/(label+'.json');write_new(params,dict(p,label=label))
    fixed=dict(j,label=label,params=source(params),watchdog=source(HERE/'g4_chunk_watchdog_m7_300s_v1.py'),
               native_result=str(WORK/'native_chunks_v2'/label/'worker_result.json'),
               watchdog_result=str(WORK/'chunk_control_v2'/label/'watchdog_result.json'))
    sources=[source(path) for path in (view_path, j['watchdog_result'],j['native_result'],Path(__file__))]+new_sources
    replacement=dict(v,utc=utc(),jobs=[fixed],source_manifest=v['source_manifest']+sources,
                     only_runtime_budget_changed=True,native_solve_budget_s=300,external_solve_stage_budget_s=330,
                     physical_mesh_cores_or_acceptance_modified=False,one_attempt_only=True)
    write_new(new_view,replacement)
    write_new(new_train,dict(tr,utc=utc(),required_M7_view=source(new_view),
                             source_manifest=tr['source_manifest']+[source(new_view),source(train_path)],
                             identical_training_and_holdout_jobs=True,G4_pass=False))
    print('SINGLE_M7_TIMEOUT_RECOVERY_PREPARED',new_view,flush=True)
    guard()


if __name__=='__main__':
    ps=argparse.ArgumentParser()
    for key in ('view','train','retry','train-after-retry'):
        ps.add_argument('--'+key,type=Path,required=True)
    a=ps.parse_args();main(a.view,a.train,a.retry,a.train_after_retry)
