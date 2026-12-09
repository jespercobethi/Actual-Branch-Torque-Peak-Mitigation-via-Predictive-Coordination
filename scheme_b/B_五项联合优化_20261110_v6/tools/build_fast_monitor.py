from common import *
import subprocess,os
source=(OLD/'csim/closed_loop_simulator_verified.c').read_text(encoding='utf-8')
old=' b4_reset();b4_monitor_gateway(3,out,8,in);memcpy(mon,out[0]->data,120);*nms=3;memcpy(ms,out[1]->data,24);memcpy(delta,out[2]->data,120);'
assert source.count(old)==1
new='''
 /* Same causal complementary estimator, reused frozen actor propagation. */
 double dx_fast[3],next_ms[3];
 for(i=0;i<3;i++){
  double rel=raw[4*i+1]/a->p[PG_N+i]-raw[13];
  double elastic=a->p[PG_K+i]*(raw[4*i]/a->p[PG_N+i]-raw[12])+a->p[PG_C+i]*rel;
  next_ms[i]=*nms?a->p[PG_ALPHA_OBS]*ms[i]+(1-a->p[PG_ALPHA_OBS])*elastic:elastic;
  dx_fast[i]=(elastic-next_ms[i])/a->p[PG_K+i];
 }
 for(i=0;i<15;i++){double change=0;for(int j=0;j<3;j++)change+=a->model[i+15*j]*dx_fast[j];delta[i]=change;mon[i]=z[DG_PREDICTIONS+i]+change;}
 memcpy(ms,next_ms,24);*nms=3;
'''
source=source.replace(old,new)
p=ROOT/'csim/fast_monitor_simulator.c';assert not p.exists();p.write_text(source,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];exe=WORK/'build/fast_monitor.exe';assert not exe.exists()
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/zig_cache_fast'))
cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-DV6_BLEND=0','-I',str(ROOT/'runtime'),str(p),'-o',str(exe)]
r=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert r.returncode==0,r.stderr.decode(errors='replace')
protocol=dict(status='FAST_MONITOR_SOURCE_FROZEN_BEFORE_OUTPUT',utc=utc(),source_sha256=sha(p),exe=str(exe),exe_sha256=sha(exe),command=cmd,
 mathematical_policy_changed=False,equivalence_tasks=96,maximum_forecast_difference_Nm=.0001,physical_arrays_exact=True,
 paired_timing_cases=['W001','T001','R001','Q001','W003','T003'],order_per_case=['baseline','fast','fast','baseline'],all_samples_retained=True,
 first_periods_included=True,maximum_ms=1,p99_ms=.8,IO_allocation_and_profile_generation_outside_period=True,plant_and_protected_numeric_checksum_inside_period=True,
 cold_MATLAB_JIT_initialization_not_in_this_C_scope=True,hardware_WCET=False)
write(ROOT/'config/fast_monitor_protocol.json',protocol);print('FAST_MONITOR_BUILT',flush=True)
