from common import *
import subprocess,os,math
m=read(PARENT/'config/monitor_config.json');gamma=read(PARENT/'config/calibrated_interval.json')['gamma']
features=['raw_error_deg','blade_speed_deg_s','received_capacity_min_A','received_capacity_max_A','slow_support_utilization','consistency_residual_Nm','measured_dq_peak_A','estimated_branch_torque_peak_Nm','fast_support_utilization','monitor_correction_1ms_Nm']
def matrix(which):
 rows=[]
 for context in ['1','2']:
  v=[]
  for feature in features:
   bound=m['observed_feature_domains'][context][feature];value=None if bound is None else bound[which];v.append('NAN' if value is None else repr(float(value)))
  rows.append('{'+','.join(v)+'}')
 return '{'+','.join(rows)+'}'
header='#ifndef B10_MONITOR_COEFFICIENTS_H\n#define B10_MONITOR_COEFFICIENTS_H\nstatic const double B10_GAMMA='+repr(gamma)+';\nstatic const double B10_MIN[2][10]='+matrix('expanded_min')+';\nstatic const double B10_MAX[2][10]='+matrix('expanded_max')+';\n#endif\n'
p=ROOT/'native/monitor_coefficients.h';assert not p.exists();p.write_text(header,encoding='utf-8')
runtime=(PARENT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/handoff_controller_mex.c');(ROOT/'runtime/controller_production.c').write_text(runtime,encoding='utf-8')
source=(PARENT/'csim/fast_monitor_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_production.c').replace('#include <float.h>','#include <float.h>\n#include "../native/monitor_coefficients.h"',1)
source=source.replace('*timing,*wtau,*wcheck;} Output;','*timing,*wtau,*wcheck,*narrowlo,*narrowhi,*domain;} Output;')
anchor='o.wcheck=allocd(w);return o;';assert source.count(anchor)==1;source=source.replace(anchor,'o.wcheck=allocd(w);o.narrowlo=allocd(15*c);o.narrowhi=allocd(15*c);o.domain=allocd(10*c);return o;')
anchor='o->hi[mi+a->no*n]=fmax(legacy+ml,mon[n]+mt);';assert source.count(anchor)==1
source=source.replace(anchor,anchor+'o->narrowlo[mi+a->no*n]=mon[n]-B10_GAMMA*mt;o->narrowhi[mi+a->no*n]=mon[n]+B10_GAMMA*mt;')
anchor='''   }
  }
  double applied[3],u[6],raw[6],sat[3],power[3];''';assert source.count(anchor)==1
source=source.replace(anchor,'''   }
   double feature[10]={z[DG_RAW_ERROR_DEG],z[DG_SPEED_DEG_S],fmin(reported[0],fmin(reported[1],reported[2])),fmax(reported[0],fmax(reported[1],reported[2])),z[DG_SLOW_UTIL],z[DG_CONSISTENCY],0,0,fabs(z[DG_FAST_SUPPORT])/fmax(z[DG_CAPACITY_SUM],1),0};
   for(i=0;i<3;i++){feature[6]=fmax(feature[6],hypot(frame[4*i+2],frame[4*i+3]));feature[7]=fmax(feature[7],fabs(z[DG_TAUHAT+i]));feature[9]=fmax(feature[9],fabs(delta[i]));}
   for(i=0;i<10;i++)o->domain[mi+a->no*i]=!isfinite(feature[i])||!isfinite(B10_MIN[context][i])||!isfinite(B10_MAX[context][i])?2:(feature[i]<B10_MIN[context][i]||feature[i]>B10_MAX[context][i]?1:0);
  }
  double applied[3],u[6],raw[6],sat[3],power[3];''')
anchor='   for(r=k-9;r<=k;r++){';assert source.count(anchor)==1
source=source.replace(anchor,'   for(j=0;j<15;j++){checksum=consume_double(checksum,o->narrowlo[mi+a->no*j]);checksum=consume_double(checksum,o->narrowhi[mi+a->no*j]);}\n   for(j=0;j<10;j++)checksum=consume_double(checksum,o->domain[mi+a->no*j]);\n'+anchor)
source=source.replace('fwrite("B4OUT001",1,8,f);','fwrite("B10OUT01",1,8,f);')
source=source.replace('o->timing,o->wtau,o->wcheck};','o->timing,o->wtau,o->wcheck,o->narrowlo,o->narrowhi,o->domain};')
source=source.replace('c,903*(size_t)a->nw,a->nw};','c,903*(size_t)a->nw,a->nw,15*c,15*c,10*c};')
source=source.replace('for(i=0;i<19;i++)if(fwrite','for(i=0;i<22;i++)if(fwrite')
anchor='Input a;load_input(argv[1],&a);Output o=allocate_output(&a);simulate(&a,&o);';assert source.count(anchor)==1
source=source.replace(anchor,'FILE*existing=fopen(argv[2],"rb");if(existing){fclose(existing);fprintf(stderr,"Refuse overwrite\\n");return 92;}double startup=clock_ms();Input a;load_input(argv[1],&a);Output o=allocate_output(&a);printf("B10_READY initialization_ms=%.9f\\n",clock_ms()-startup);simulate(&a,&o);')
source=source.replace('CSIM_FULL_CLOSED_LOOP_DONE','B10_FULL_CLOSED_LOOP_DONE')
target=ROOT/'csim/merged_monitor_simulator.c';assert not target.exists();target.write_text(source,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json');exe=WORK/'build/b10_production.exe';assert not exe.exists();env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_merged'))
command=[compiler['compiler'],'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-I',str(ROOT/'runtime'),str(target),'-o',str(exe)]
p=subprocess.run(command,capture_output=True,timeout=180,env=env);(ROOT/'logs/merged_compile.log').write_bytes(p.stdout+p.stderr);assert p.returncode==0,p.stderr.decode(errors='replace')
spec=dict(status='MERGED_MONITOR_FROZEN_BEFORE_FIRST_OUTPUT',utc=utc(),exe=str(exe),exe_sha256=sha(exe),command=command,output_magic='B10OUT01',gamma=gamma,domain_features=features,
 domain_codes={'0':'within_known_expanded_domain','1':'confirmed_outside','2':'unknown_value_or_unknown_domain'},
 original_actor_unchanged=True,old_outer_hull_retained=True,new_calibrated_endpoints_in_same_timed_period=True,all_new_products_consumed_before_timestamp=True,
 startup_IO_allocation_separately_reported=True,cold_start_not_declared_1ms_pass=True,no_physical_or_probability_safety_certificate=True,
 equivalence_cases='Prior96W/T/R/Q plus prior new80H/Z, reused only as implementation regression; zero new statistical units',
 paired_timing_cases=['W001','T001','R001','Q001','W003','T003'],paired_order=['old','merged','merged','old'],all_first_periods_included=True,p99_target_ms=.8,max_target_ms=1,hardware_WCET=False)
write(ROOT/'config/merged_backend.json',spec)
paths=[target,ROOT/'native/monitor_coefficients.h',ROOT/'runtime/controller_production.c',ROOT/'native/handoff_controller_mex.c',ROOT/'native/handoff_current_mex.c',ROOT/'native/monitor_mex.c',ROOT/'native/handoff_layout.h',ROOT/'native/qp_core.h',ROOT/'runtime/mex.h',ROOT/'config/merged_backend.json']
write(ROOT/'evidence/merged_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_outputs=True));print('B10_MERGED_BACKEND_BUILT',flush=True)
