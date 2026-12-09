"""Build new passive-loss extension, leaving validated v1 source unchanged."""
from g4_cpp_common import *
import subprocess,time,argparse

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);a=p.parse_args();guard()
    directory=WORK/'build'/a.tag;directory.mkdir(parents=True,exist_ok=False);dll=directory/'g4_dissipative_backend.dll'
    compiler=Path('E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe')
    command=[str(compiler),'c++','-std=c++17','-shared','-target','x86_64-windows-gnu','-O2',
             '-fno-fast-math','-ffp-contract=off','-fno-exceptions','-fno-rtti','-nostdlib++',
             str(HERE/'g4_dissipative_backend.cpp'),'-o',str(dll)]
    start=time.monotonic();r=subprocess.run(command,capture_output=True,timeout=600,env=dict(os.environ),cwd=directory)
    log=directory/'compile.log';log.write_bytes(r.stdout+r.stderr)
    receipt=dict(utc=utc(),actual_exit_code=r.returncode,elapsed_s=time.monotonic()-start,command=command,
        dll=str(dll),dll_sha256=sha(dll) if dll.exists() else None,log=str(log),log_sha256=sha(log),
        sources=[dict(path=str(HERE/n),sha256=sha(HERE/n)) for n in ['g4_dissipative_backend.cpp','g4_backend.cpp','g4_backend.h']],
        environment={k:os.environ.get(k) for k in ['TEMP','TMP','PYTHONPYCACHEPREFIX','XDG_CACHE_HOME','MPLCONFIGDIR',
                                                'NUMBA_CACHE_DIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']},
        noncopper_loss_components=['PM eddy','stator core auxiliary','rotor core auxiliary'],
        low_speed_assumption='P=P(first_positive_speed)*(omega/first_positive_speed)^2; tau(0)=0',
        moving_torque_used_in_conservative_plant=False,additional_10W_mechanical_torque_added=False,
        formal_G4_tasks=0,G4_pass=False)
    write_new(EVIDENCE/(a.tag+'_compile_receipt.json'),receipt)
    print('DISSIPATIVE_COMPILE_EXIT',r.returncode,flush=True)
    if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace'))
    guard()
