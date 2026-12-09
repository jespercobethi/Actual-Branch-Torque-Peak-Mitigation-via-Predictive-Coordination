"""One new isolated compile, plus a read-only provenance audit of production G1."""
from g4_cpp_common import *
import subprocess
import time
import re
import shutil


def audit_and_snapshot(tag):
    active=read(ROOT/'config/active_controller_current.json')
    freeze=read(EVIDENCE.parent/'g1_reverse_repair_20261112_v36/pipeline_frozen.json')
    old=ROOT/'g1_reverse_repair_20261112_v36'
    start=old/'csim/v37_pipeline.c'
    sources=set()
    def visit(path):
        path=path.resolve()
        if path in sources:return
        sources.add(path)
        for included in re.findall(r'^\s*#include\s+"([^"]+)"',path.read_text(encoding='utf-8'),re.M):
            choices=[path.parent/included,old/'runtime'/included,old/'native'/included]
            child=next((q for q in choices if q.is_file()),None)
            if child is None:raise FileNotFoundError((path,included))
            visit(child)
    visit(start)
    destination=HERE/'legacy_snapshot_v1'
    rows=[]
    for source in sorted(sources):
        target=destination/source.relative_to(old)
        target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            if sha(target)!=sha(source):raise ValueError('SNAPSHOT_SOURCE_CHANGED')
        else:shutil.copyfile(source,target)
        rows.append(dict(source=str(source),copy=str(target),sha256=sha(source)))
    expected=active['pipeline_sha256']
    if sha(active['pipeline'])!=expected or freeze['sha256']!=expected:
        raise ValueError('PRODUCTION_PIPELINE_HASH_MISMATCH')
    # The old binary layout has no nonlinear field map, temperature planes,
    # nominal model identity, realization hash or resource-contract binding.
    result=dict(utc=utc(),status='READ_ONLY_AUDIT_AND_EXACT_SOURCE_SNAPSHOT',
        production_language='C, compiled by Zig cc; not C++',
        production_executable=active['pipeline'],production_sha256=expected,
        original_compile=freeze['command'],files=rows,
        old_input_magic='B4SIM001',old_output_magic='B41OUT01',
        old_input_layout=dict(header_bytes=40,actual_parameter_doubles=31,
            actual_parameter_fields=['Rs3','Ld3','Lq3','psi3','J3','b3','N3','k3','c3','p','Jbeta','bbeta','bus'],
            nominal_parameter_doubles=82,nominal_model_doubles=450,
            nominal_model_offset_bytes=40+31*8+82*8,
            covariance_or_model_binding_hash_in_binary=False),
        causal_call_boundary=['current measured state14','current reference2','current received capability3'],
        old_electrical_model='Linear constant Ld/Lq/psi dq plant and current-PI feedforward',
        old_predictor='450-entry fixed 11-state nominal mechanical/torque-response propagator',
        nonlinear_model_in_old_input=False,new_field_map_must_not_reuse_old_cache=True,
        snapshot_for_audit_only=True,old_controller_not_automatically_accepted_for_G4=True,
        prior_calibration_intervals_not_validated_for_new_Md=True,
        G4_pass=False,formal_G4_tasks=0)
    out=EVIDENCE/(tag+'_production_source_audit.json');write_new(out,result)
    return out


def build(tag='g4_cpp_build_v1'):
    guard()
    out=WORK/'build'/tag
    out.mkdir(parents=True,exist_ok=False)
    exe=out/'g4_backend.dll'
    compiler=Path('E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe')
    command=[str(compiler),'c++','-std=c++17','-shared','-target','x86_64-windows-gnu',
             '-O2','-fno-fast-math','-ffp-contract=off','-fno-exceptions','-fno-rtti',
             '-nostdlib++',str(HERE/'g4_backend.cpp'),'-o',str(exe)]
    start=time.monotonic()
    process=subprocess.run(command,capture_output=True,timeout=600,env=dict(os.environ),cwd=out)
    log=out/'compile.log';log.write_bytes(process.stdout+process.stderr)
    receipt=dict(utc=utc(),actual_exit_code=process.returncode,command=command,
        elapsed_s=time.monotonic()-start,compiler_sha256=sha(compiler),
        log=str(log),log_sha256=sha(log),
        source_files=[dict(path=str(p),sha256=sha(p)) for p in [HERE/'g4_backend.cpp',HERE/'g4_backend.h']],
        executable=str(exe),executable_sha256=sha(exe) if exe.exists() else None,
        build_temp_cache_root=str(WORK),C_project_cache_writes=False,
        formal_G4_tasks=0,G4_pass=False)
    path=EVIDENCE/(tag+'_compile_receipt.json');write_new(path,receipt)
    print('COMPILE_EXIT',process.returncode,'elapsed_s',round(receipt['elapsed_s'],3),flush=True)
    if process.returncode:raise RuntimeError(process.stderr.decode(errors='replace')[-10000:])
    guard()
    return exe,path


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--tag',default='g4_cpp_build_v1')
    args=parser.parse_args()
    audit=audit_and_snapshot(args.tag);exe,receipt=build(args.tag)
    print('BUILT',exe,'receipt',receipt,'source_audit',audit,flush=True)
