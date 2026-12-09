from common import *
import subprocess,os
spec=read(ROOT/'config/v10_protocol.json')['control']
write(ROOT/'config/modal_damping_details.json',dict(utc=utc(),estimated_excess_gate='clip((abs(sum(fused_tau))-abs(filtered_blade_load))/(.1*max(abs(filtered_blade_load),100)),0,1), require same sign',
 damping_applied_before_original_impulse_and_total_capacity_clipping=True,diagnostic_slots_62_to64='Applied total-target correction times current capacity shares; not a counterfactual full-trajectory input difference',
 ideal_three_state_linearization_only=True,no_claim_of_global_nonlinear_stability=True))
text=(PARENT/'native/share_guard_controller.c').read_text(encoding='utf-8')
text=text.replace('#define PI ', '#ifndef V10_ZETA\n#define V10_ZETA 0\n#endif\n#ifndef V10_EXCESS_GATE\n#define V10_EXCESS_GATE 0\n#endif\n#define PI ',1)
text=text.replace(' double compensationBlend;', ' double dampingTargetDelta=0;double compensationBlend;',1)
anchor='  shaped=g1_clip(shaped,loTotal,hiTotal);shaped=g1_clip(shaped,g1_sum3(base.lo),g1_sum3(base.hi));';assert text.count(anchor)==1
replacement='''
  if(V10_ZETA>0){
   double Jm=g1_sum3(mm),Ksum=p[PG_K]+p[PG_K+1]+p[PG_K+2];
   if(!(Jm>0&&p[PG_JBETA]>0&&Ksum>0))mexErrMsgIdAndTxt("v10:Nominal","Invalid nominal common-mode inertia/stiffness");
   double wn=sqrt(Ksum*(1/Jm+1/p[PG_JBETA])),vr=g1_sum3(mom)/Jm;
   double gate=1,load=s[ST_LOAD_LPF],ft=g1_sum3(fused);
   if(V10_EXCESS_GATE)gate=ft*load<0?0:g1_clip((fabs(ft)-fabs(load))/(.1*fmax(fabs(load),100)),0,1);
   double correction=-activation*gate*2*V10_ZETA*wn*Jm*(vr-y[13]);
   double oldTarget=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));
   shaped+=correction;shaped=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));
   dampingTargetDelta=shaped-oldTarget;
  }else{
   shaped=g1_clip(shaped,loTotal,hiTotal);shaped=g1_clip(shaped,g1_sum3(base.lo),g1_sum3(base.hi));
  }
'''
text=text.replace(anchor,replacement)
anchor=' d[DG_COMP_BLEND]=compensationBlend;';assert text.count(anchor)==1
text=text.replace(anchor,' for(i=0;i<3;i++)d[DG_DAMPING+i]=dampingTargetDelta*chosen.rho[i];\n'+anchor)
target=ROOT/'native/modal_damping_controller.c';assert not target.exists();target.write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_modal.c').write_text((PARENT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/modal_damping_controller.c'),encoding='utf-8')
(ROOT/'csim/modal_simulator.c').write_text((PARENT/'csim/fast_monitor_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_modal.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json');assert sha(compiler['compiler'])==compiler['exe_sha256']
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_modal'))
variants=[('zero_original',0,0,0),('zero_protected',0,0,.75)]
variants += [(f'modal_z{round(z*1000):03d}_e{gate}_p{int(blend>0)}',z,gate,blend) for blend in [0,.75] for gate in [0,1] for z in spec['added_damping_ratios']]
builds=[]
for name,z,gate,blend in variants:
 exe=WORK/'build'/(name+'.exe');assert not exe.exists()
 cmd=[compiler['compiler'],'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV10_ZETA={z}',f'-DV10_EXCESS_GATE={gate}',f'-DV6_BLEND={blend}','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/modal_simulator.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(ROOT/'logs'/('compile_'+name+'.log')).write_bytes(p.stdout+p.stderr);assert p.returncode==0,(name,p.stderr.decode(errors='replace'))
 builds.append(dict(name=name,zeta=z,excess_gate=gate,protected_minimax=bool(blend),exe=str(exe),sha256=sha(exe),actual_exit_code=0,command=cmd));print('BUILT '+name,flush=True)
write(ROOT/'evidence/modal_build.json',dict(utc=utc(),builds=builds))
paths=[ROOT/'native/modal_damping_controller.c',ROOT/'native/minimax_peak.h',ROOT/'native/share_fraction.h',ROOT/'native/handoff_layout.h',ROOT/'native/qp_core.h',ROOT/'runtime/controller_modal.c',ROOT/'runtime/mex.h',ROOT/'csim/modal_simulator.c',ROOT/'config/v10_protocol.json',ROOT/'config/modal_damping_details.json']
write(ROOT/'evidence/modal_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_any_modal_output=True))
