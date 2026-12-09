from common import *
import re,subprocess,os
actor=(ROOT/'native/handoff_controller_mex.c').read_text(encoding='utf-8')
old='LARGE_INTEGER c,f;QueryPerformanceCounter(&c);QueryPerformanceFrequency(&f);return (double)c.QuadPart/(double)f.QuadPart;'
assert actor.count(old)==1
actor=actor.replace(old,'LARGE_INTEGER c;QueryPerformanceCounter(&c);return (double)c.QuadPart/B10_frequency();')
(ROOT/'native/handoff_cached_timer.c').write_text(actor,encoding='utf-8')
runtime=(ROOT/'runtime/controller_production.c').read_text(encoding='utf-8').replace('../native/handoff_controller_mex.c','../native/handoff_cached_timer.c')
anchor='#include <windows.h>';assert runtime.count(anchor)==1
runtime=runtime.replace(anchor,anchor+'''
/*Serial executable runtime. QPF is constant throughout a system boot.*/
static LARGE_INTEGER B10_frequency_value;
static unsigned B10_frequency_queries;
static double B10_frequency(void){
 if(B10_frequency_value.QuadPart==0){if(!QueryPerformanceFrequency(&B10_frequency_value)||B10_frequency_value.QuadPart<=0)exit(95);B10_frequency_queries++;}
 return (double)B10_frequency_value.QuadPart;
}
''',1)
old='LARGE_INTEGER c,f;QueryPerformanceCounter(&c);QueryPerformanceFrequency(&f);return 1000.*c.QuadPart/f.QuadPart;';assert runtime.count(old)==1
runtime=runtime.replace(old,'LARGE_INTEGER c;QueryPerformanceCounter(&c);return 1000.*c.QuadPart/B10_frequency();')
(ROOT/'runtime/controller_cached_timer.c').write_text(runtime,encoding='utf-8')
source=(ROOT/'csim/merged_monitor_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_production.c','../runtime/controller_cached_timer.c')
assert source.count('double startup=clock_ms();')==1
source=source.replace('double startup=clock_ms();','B10_frequency();double startup=clock_ms();',1)
source=source.replace('printf("B10_FULL_CLOSED_LOOP_DONE','printf("B10_QPF_QUERIES=%u\\n",B10_frequency_queries);printf("B10_FULL_CLOSED_LOOP_DONE',1)
target=ROOT/'csim/merged_cached_timer.c';assert not target.exists();target.write_text(source,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];exe=WORK/'build/b10_cached_timer.exe';assert not exe.exists();env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_qpf'))
cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-I',str(ROOT/'runtime'),str(target),'-o',str(exe)]
p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace')
spec=read(ROOT/'config/merged_backend.json');spec.update(status='CACHED_PLATFORM_FREQUENCY_BACKEND_FROZEN',utc=utc(),exe=str(exe),exe_sha256=sha(exe),command=cmd,
 numerical_work_or_diagnostics_removed=False,per_QP_timing_still_measured=True,frequency_query_policy='One QPF lookup per executable process before READY; QPC calls/timestamp formula retained',
 official_basis_url='https://learn.microsoft.com/en-us/windows/win32/api/profileapi/nf-profileapi-queryperformancefrequency',serial_runtime_only=True)
write(ROOT/'config/cached_timer_backend.json',spec)
paths=[target,ROOT/'runtime/controller_cached_timer.c',ROOT/'native/handoff_cached_timer.c',ROOT/'native/monitor_coefficients.h',ROOT/'native/handoff_current_mex.c',ROOT/'native/monitor_mex.c',ROOT/'native/handoff_layout.h',ROOT/'native/qp_core.h',ROOT/'runtime/mex.h',ROOT/'config/cached_timer_backend.json']
write(ROOT/'evidence/cached_timer_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_any_cached_output=True))
(WORK/'merged_cached').mkdir()
verify=(ROOT/'tools/verify_merged_backend.py').read_text(encoding='utf-8').replace('config/merged_backend.json','config/cached_timer_backend.json').replace('evidence/merged_source_freeze.json','evidence/cached_timer_source_freeze.json').replace("WORK/'merged'","WORK/'merged_cached'").replace("WORK/'merged_bad'","WORK/'cached_bad'").replace('evidence/merged_regression_progress.json','evidence/cached_regression_progress.json').replace('reports/merged_backend_acceptance.json','reports/cached_timer_acceptance.json')
verify=verify.replace("log=p.stdout.decode();ready=", "log=p.stdout.decode();assert 'B10_QPF_QUERIES=1' in log;ready=")
(ROOT/'tools/verify_cached_timer.py').write_text(verify,encoding='utf-8')
print('CACHED_QPF_BACKEND_BUILT_ALL_DIAGNOSTICS_RETAINED',flush=True)
