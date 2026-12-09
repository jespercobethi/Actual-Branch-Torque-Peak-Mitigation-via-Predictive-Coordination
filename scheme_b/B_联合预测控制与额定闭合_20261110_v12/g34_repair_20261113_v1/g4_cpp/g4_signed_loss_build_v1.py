"""Build the signed kernel and identical inherited integrator in a new E-drive folder."""
from g4_cpp_common import HERE, WORK, EVIDENCE, guard, sha, utc, write_new
import argparse
import os
import subprocess
import time


def main(tag):
    guard()
    folder = WORK/'build'/tag; folder.mkdir(parents=True,exist_ok=False)
    source = HERE/'g4_dissipative_fast_v1.cpp'
    old = source.read_text(encoding='utf-8')
    edge = 'extern "C" G4_API void*g4_loss_plant_create'
    assert old.count(edge)==1
    first = folder/'g4_dissipative_signed_v1.cpp'
    first.write_text('#include "g4_backend_fast_v1.cpp"\n#include "g4_signed_loss_kernel_v1.h"\n'+edge+old.split(edge)[1],encoding='utf8')
    inherited = [(HERE/'g4_regression_fast_v1.cpp','g4_dissipative_fast_v1.cpp',first.name,'g4_regression_signed_v1.cpp'),
                 (HERE/'g4_fast_helpers_v1.cpp','g4_regression_fast_v1.cpp','g4_regression_signed_v1.cpp','g4_fast_helpers_signed_v1.cpp')]
    generated = [first]
    for src,match,replacement,target in inherited:
        text = src.read_text(encoding='utf-8'); assert text.count(f'"{match}"')==1
        dst = folder/target; dst.write_text(text.replace(f'"{match}"',f'"{replacement}"'),encoding='utf-8'); generated.append(dst)
    dll = folder/'g4_signed_loss.dll'; log = folder/'compile.log'
    cc = 'E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe'
    command = [cc,'c++','-std=c++17','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math',
               '-ffp-contract=off','-fno-exceptions','-fno-rtti','-nostdlib++','-I',str(HERE),str(generated[-1]),'-o',str(dll)]
    started = time.monotonic()
    run = subprocess.run(command,cwd=folder,env=dict(os.environ),capture_output=True,timeout=600)
    log.write_bytes(run.stdout+run.stderr)
    inputs = [source,HERE/'g4_signed_loss_kernel_v1.h',HERE/'g4_backend_fast_v1.cpp',
              HERE/'g4_backend.h',*[x[0] for x in inherited]]
    write_new(EVIDENCE/(tag+'_compile_receipt.json'),dict(utc=utc(),command=command,actual_exit_code=run.returncode,
        elapsed_s=time.monotonic()-started,dll=str(dll),dll_sha256=sha(dll) if dll.exists() else None,
        sources={str(x):sha(x) for x in [*inputs,*generated]},log=str(log),log_sha256=sha(log),
        inherited_physics_solver_equations_unchanged=True,physical_loss_model_accepted=False,G4_pass=False))
    print(f'G4_SIGNED_LOSS_BUILD {run.returncode} {dll}',flush=True)
    if run.returncode: raise RuntimeError(run.stderr.decode(errors='replace'))
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);args=p.parse_args()
    assert args.tag.isascii() and args.tag.replace('_','').isalnum()
    main(args.tag)
