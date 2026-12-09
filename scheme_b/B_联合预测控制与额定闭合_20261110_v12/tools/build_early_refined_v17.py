from common import *
import subprocess,os
write(ROOT/'config/early_refined_v17_protocol.json',dict(utc=utc(),before_outcomes=True,reason='Observed96 startutil0.70 improvedstress to4.887percent, all other gates passed; startutil0.55 harmedtracking in6taskpilot. Refine between these observed endpoints, no holdout consulted.',activation_util_start=[.6,.65,.675],lead_fractions=[.5,1.],charge_rate=0,maximum_changed_pilot=36,maximum_extension=576,all_original_information_physics_ledger_and_thresholds_unchanged=True,independent_seeds_locked=True))
text=(V10/'native/load_lead_controller.c').read_text(encoding='utf-8')
text=text.replace('#define PI ','#ifndef V17_UTIL\n#define V17_UTIL .85\n#endif\n#ifndef V17_CHARGE\n#define V17_CHARGE 0\n#endif\n#define PI ',1)
old='if(util>=p[PG_UTIL_START])s[ST_MODE]=1;else if(util<=p[PG_UTIL_OFF])s[ST_MODE]=0;';assert old in text;text=text.replace(old,'if(util>=V17_UTIL)s[ST_MODE]=1;else if(util<=V17_UTIL-.1)s[ST_MODE]=0;')
old='  if(V11_LEAD>0){';assert text.count(old)==1
new='''  if(V17_CHARGE>0){
   double maximumEstimate=fmax(fabs(fused[0]),fmax(fabs(fused[1]),fabs(fused[2])));
   double desiredCredit=fmin(.1*maxCredit,J*fmax(0,vref-y[13]));
   if(maximumEstimate<.8*p[PG_LIMIT])shaped+=activation*V17_CHARGE*fmax(0,desiredCredit-s[ST_CREDIT]);
  }
''';text=text.replace(old,new+old)
(ROOT/'native/early_refined_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_early_refined.c').write_text((V10/'runtime/controller_lead.c').read_text(encoding='utf-8').replace('../native/load_lead_controller.c','../native/early_refined_controller.c'),encoding='utf-8')
(ROOT/'csim/early_refined_simulator.c').write_text((V10/'csim/lead_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_lead.c','../runtime/controller_early_refined.c').replace('B4OUT001','B17OUT01'),encoding='utf-8')
variants=[('early_refined_off',.85,0,1.,False)]+[(f'early_refined_u{round(u*1000)}_f{round(e*10)}',u,0,e,True) for u in [.6,.65,.675] for e in [.5,1.]]
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_early'));builds=[]
for name,u,c,e,enabled in variants:
 exe=WORK/'build'/(name+'.exe');assert not exe.exists();cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV17_UTIL={u}',f'-DV17_CHARGE={c}',f'-DV11_LEAD={e}','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/early_refined_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=enabled,util=u,charge=c,lead_fraction=e,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_EARLY '+name,flush=True)
write(ROOT/'evidence/early_refined_build.json',dict(utc=utc(),builds=builds));(WORK/'early_refined_pilot').mkdir()
paths=[ROOT/'native'/n for n in ['early_refined_controller.c','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_early_refined.c',ROOT/'runtime/mex.h',ROOT/'csim/early_refined_simulator.c',ROOT/'config/early_refined_v17_protocol.json']
write(ROOT/'evidence/early_refined_source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
(ROOT/'tools/early_refined_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B17OUT01'),encoding='utf-8')
pilot=(ROOT/'tools/run_extended_lead_pilot.py').read_text(encoding='utf-8').replace('extended_lead','early_refined').replace('planned=61','planned=37').replace('ALL10_EXTENDED_LEAD','ALL6_EARLY_REFINED')
(ROOT/'tools/run_early_refined_pilot.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_extended_lead_extension.py').read_text(encoding='utf-8').replace('extended_lead','early_refined');(ROOT/'tools/run_early_refined_extension.py').write_text(extension,encoding='utf-8')
print('EARLY_CREDIT_FROZEN',flush=True)
