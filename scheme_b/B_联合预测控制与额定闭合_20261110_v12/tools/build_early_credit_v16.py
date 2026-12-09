from common import *
import subprocess,os
write(ROOT/'config/early_credit_v16_protocol.json',dict(utc=utc(),before_outcomes=True,diagnosis='Old observed stress peaks occur while received current caps are already saturated and the original impulse account is near its reserve. Increasing load lead alone saturates at4.33percent stress gain.',activation_util_start=[.55,.7,.85],activation_util_off='start-.1',lead_fractions=[1.,4.],credit_charge_rate_s_inverse=[0.,10.],charge_rule='activation*rate*max(0,min(.1*J*maxRate,J*max(0,vref-measured_blade_speed))-credit) only while max|fusedshaft|<.8*researchlimit',reason='Build admissible forward impulse from current tracking headroom before torsional peak, then original shaper may spend it; no future load/current knowledge',base_reference_ledger_and_original_bounds_unchanged=True,current_PI_resources_physics_raw_task_unchanged=True,maximum_pilot=72,maximum_extension=1152,independent_seeds_locked=True))
text=(V10/'native/load_lead_controller.c').read_text(encoding='utf-8')
text=text.replace('#define PI ','#ifndef V16_UTIL\n#define V16_UTIL .85\n#endif\n#ifndef V16_CHARGE\n#define V16_CHARGE 0\n#endif\n#define PI ',1)
old='if(util>=p[PG_UTIL_START])s[ST_MODE]=1;else if(util<=p[PG_UTIL_OFF])s[ST_MODE]=0;';assert old in text;text=text.replace(old,'if(util>=V16_UTIL)s[ST_MODE]=1;else if(util<=V16_UTIL-.1)s[ST_MODE]=0;')
old='  if(V11_LEAD>0){';assert text.count(old)==1
new='''  if(V16_CHARGE>0){
   double maximumEstimate=fmax(fabs(fused[0]),fmax(fabs(fused[1]),fabs(fused[2])));
   double desiredCredit=fmin(.1*maxCredit,J*fmax(0,vref-y[13]));
   if(maximumEstimate<.8*p[PG_LIMIT])shaped+=activation*V16_CHARGE*fmax(0,desiredCredit-s[ST_CREDIT]);
  }
''';text=text.replace(old,new+old)
(ROOT/'native/early_credit_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_early_credit.c').write_text((V10/'runtime/controller_lead.c').read_text(encoding='utf-8').replace('../native/load_lead_controller.c','../native/early_credit_controller.c'),encoding='utf-8')
(ROOT/'csim/early_credit_simulator.c').write_text((V10/'csim/lead_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_lead.c','../runtime/controller_early_credit.c').replace('B4OUT001','B16OUT01'),encoding='utf-8')
variants=[('early_off',.85,0,1.,False)]+[(f'early_u{round(u*100)}_c{round(c)}_f{round(e)}',u,c,e,True) for u in [.55,.7,.85] for c in [0.,10.] for e in [1.,4.]]
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_early'));builds=[]
for name,u,c,e,enabled in variants:
 exe=WORK/'build'/(name+'.exe');assert not exe.exists();cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV16_UTIL={u}',f'-DV16_CHARGE={c}',f'-DV11_LEAD={e}','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/early_credit_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=enabled,util=u,charge=c,lead_fraction=e,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_EARLY '+name,flush=True)
write(ROOT/'evidence/early_credit_build.json',dict(utc=utc(),builds=builds));(WORK/'early_credit_pilot').mkdir()
paths=[ROOT/'native'/n for n in ['early_credit_controller.c','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_early_credit.c',ROOT/'runtime/mex.h',ROOT/'csim/early_credit_simulator.c',ROOT/'config/early_credit_v16_protocol.json']
write(ROOT/'evidence/early_credit_source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
(ROOT/'tools/early_credit_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B16OUT01'),encoding='utf-8')
pilot=(ROOT/'tools/run_extended_lead_pilot.py').read_text(encoding='utf-8').replace('extended_lead','early_credit').replace('planned=61','planned=73').replace('ALL10_EXTENDED_LEAD','ALL12_EARLY_CREDIT')
(ROOT/'tools/run_early_credit_pilot.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_extended_lead_extension.py').read_text(encoding='utf-8').replace('extended_lead','early_credit');(ROOT/'tools/run_early_credit_extension.py').write_text(extension,encoding='utf-8')
print('EARLY_CREDIT_FROZEN',flush=True)
