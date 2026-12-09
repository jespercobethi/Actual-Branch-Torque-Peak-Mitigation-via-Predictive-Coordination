"""Add a side-by-side serial full-cycle timer, with the exact signed physical update."""
from g4_cpp_common import HERE, WORK, EVIDENCE, guard, sha, utc, read, write_new
from pathlib import Path
import argparse
import os
import subprocess
import time


def main(tag, source_tag):
    guard()
    src_receipt=EVIDENCE/(source_tag+'_compile_receipt.json'); src=read(src_receipt)
    assert src['actual_exit_code']==0 and src['dll_sha256']==sha(src['dll'])
    assert all(sha(p)==h for p,h in src['sources'].items())
    source_dir=Path(src['dll']).parent
    body=(source_dir/'g4_dissipative_signed_v1.cpp').read_text(encoding='utf8')
    signature='extern "C" G4_API int g4_loss_run('
    assert body.count(signature)==1
    body=signature+body.split(signature)[1]
    body=body.replace('int g4_loss_run(', 'int g4_loss_run_timed(',1)
    swaps=[('void*ctx,G4Trace*out){','void*ctx,G4Trace*out,double*cycle_ms,int32_t capacity){\n'
             ' if(!t||!cycle_ms||t->n<2||(t->n-1)%10||capacity!=(t->n-1)/10)return error("BAD_TIMER_BUFFER");\n'
             ' LARGE_INTEGER frequency, begin, end;\n'
             ' if(!QueryPerformanceFrequency(&frequency)||frequency.QuadPart<=0)return error("NO_CYCLIC_TIMER");'),
           ('for(int k=0;k<t->n;k++){\n  memcpy(out->state',
            'for(int k=0;k<t->n;k++){\n  if(k<t->n-1&&k%10==0)QueryPerformanceCounter(&begin);\n  memcpy(out->state'),
           ('out->completed_steps=k+1;','out->completed_steps=k+1;\n'
            '  if(k%10==9){QueryPerformanceCounter(&end);cycle_ms[k/10]=1000.0*(end.QuadPart-begin.QuadPart)/frequency.QuadPart;}')]
    for a,b in swaps:
        if body.count(a)!=1:raise ValueError('FROZEN_DRIVER_TIMER_INSERTION_MISMATCH')
        body=body.replace(a,b)
    folder=WORK/'build'/tag; folder.mkdir(parents=True,exist_ok=False)
    code=folder/'g4_signed_cycle.cpp'; dll=folder/'g4_signed_cycle.dll'; log=folder/'compile.log'
    code.write_text('#include "g4_fast_helpers_signed_v1.cpp"\n'+body,encoding='utf8')
    command=src['command'][:-3]+['-I',str(source_dir),str(code),'-o',str(dll)]
    start=time.monotonic()
    p=subprocess.run(command,cwd=folder,capture_output=True,env=dict(os.environ),timeout=600)
    log.write_bytes(p.stdout+p.stderr)
    write_new(EVIDENCE/(tag+'_compile_receipt.json'),dict(utc=utc(),command=command,actual_exit_code=p.returncode,
        elapsed_s=time.monotonic()-start,dll=str(dll),dll_sha256=sha(dll) if dll.exists() else None,
        source_signed_receipt=dict(path=str(src_receipt),sha256=sha(src_receipt)),generated=dict(path=str(code),sha256=sha(code)),
        compile_log=dict(path=str(log),sha256=sha(log)),
        timer='QPC: frame sampling + outer actor + inverse + 10 current PI/actuator/physical RK4 steps + in-cycle trace writes',
        all_first_cycles_included=True,outliers_removed=0,formal_timing_pass=False,hardware_WCET=False,G4_pass=False))
    print(f'G4_SIGNED_CYCLE_BUILD {p.returncode} {dll}',flush=True)
    if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace'))
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);p.add_argument('--source-tag',required=True);a=p.parse_args()
    assert all(t.isascii() and t.replace('_','').isalnum() for t in (a.tag,a.source_tag))
    main(a.tag,a.source_tag)
