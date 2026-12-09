from common import *
import subprocess,os
failed=read(ROOT/'reports/new_acceptance_decisions.json');assert not failed['trajectory_joint_pass']
write(ROOT/'config/retired_v17_independent_split.json',dict(utc=utc(),status='FAILED_INDEPENDENT_VALIDATION_RETAINED_NOT_REUSED_AS_UNSEEN',failure_receipt_sha256=sha(ROOT/'reports/new_acceptance_decisions.json'),original_seeds=[3396100,3396200,3396300],negative_examples=['primaryV049:fullcapacity_spurious_intervention/currentpeak','stressS012:reverse_and_tracking_worsening'],allowed_future_use='Explicit observed regression only. Any revised policy requires a different newly frozen independent cohort.',next_unused_seed_bases=dict(calibration=3397100,primary=3397200,stress=3397300)))
write(ROOT/'config/recovery_guard_v18_protocol.json',dict(utc=utc(),before_outcomes=True,reason='V17new96reached5percent but failed current/track/reverse gates; retain failure and retire split',
 early_activation='Only when a currently received branch capacity is<99.9percent nominal. With full nominal capacities all interventions remain off and actor is exact originalwindow_cost.',
 recovery='If raw reference requires forward motion and measured blade speed<-fraction*nominalmaxRate, smoothly raise shaped total toward current slew-box upper sum, still clipped to the ORIGINAL executed impulse account.',
 reverse_start_max_rate_fractions=[.25,.4],reverse_ramp_max_rate_fraction=.05,recovery_action_blends=[.5,1.],early_util=.675,lead_fraction=1.,protected_minimax_blend=.75,
 no_new_sensor_true_parameter_future_or_offline_baseline=True,resources_PI_task_and_original_ledger_bounds_unchanged=True,maximum_old_pilot=24,maximum_counterexample_regression=8,maximum_old96extension=384,prior_failed96_not_fresh_validation=True,new_independent_seeds_locked=[3397100,3397200,3397300]))
text=(ROOT/'native/early_refined_controller.c').read_text(encoding='utf-8').replace('#include "handoff_layout.h"','#include "recovery_layout.h"')
text=text.replace('#define PI ','#ifndef V18_REVERSE\n#define V18_REVERSE .25\n#endif\n#ifndef V18_RECOVERY\n#define V18_RECOVERY 0\n#endif\n#define PI ',1)
text=text.replace(' double leadTargetDelta=0;',' double recovery=0,early_util=1e100;\n double leadTargetDelta=0;',1)
old='if(util>=V17_UTIL)s[ST_MODE]=1;else if(util<=V17_UTIL-.1)s[ST_MODE]=0;';assert old in text
new='for(i=0;i<3;i++)if(reported[i]<.999*p[PG_IMAX+i])early_util=V17_UTIL;\n if(util>=early_util)s[ST_MODE]=1;else if(util<=early_util-.1)s[ST_MODE]=0;';text=text.replace(old,new)
anchor='  {double start=seconds_now();allocate(shaped,s+ST_PREVIOUS_U,cap,p,model,at,av,&chosen);';assert text.count(anchor)==1
action='''  if(V18_RECOVERY>0&&(ref[1]>0||ref[0]>y[12])){
   recovery=V18_RECOVERY*g1_clip((-y[13]-V18_REVERSE*p[PG_MAX_RATE])/(.05*p[PG_MAX_RATE]),0,1);
   shaped=(1-recovery)*shaped+recovery*g1_sum3(base.hi);
   shaped=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));
  }
''';text=text.replace(anchor,action+anchor)
anchor=' s[ST_INITIALIZED]=1;s[ST_STEP]+=1;';text=text.replace(anchor,' d[78]=recovery;d[79]=early_util;\n'+anchor)
(ROOT/'native/recovery_controller.c').write_text(text,encoding='utf-8');(ROOT/'native/recovery_layout.h').write_text('#include "handoff_layout.h"\n#undef DG_COUNT\n#define DG_COUNT 80\n',encoding='utf-8')
(ROOT/'runtime/controller_recovery.c').write_text((V10/'runtime/controller_lead.c').read_text(encoding='utf-8').replace('../native/load_lead_controller.c','../native/recovery_controller.c'),encoding='utf-8')
(ROOT/'csim/recovery_simulator.c').write_text((V10/'csim/lead_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_lead.c','../runtime/controller_recovery.c').replace('B4OUT001','B18OUT01'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_recovery'));builds=[]
for reverse in [.25,.4]:
 for blend in [.5,1.]:
  name=f'recovery_r{round(reverse*100)}_b{round(blend*100)}';exe=WORK/'build'/(name+'.exe');cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-DV17_UTIL=.675','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0',f'-DV18_REVERSE={reverse}',f'-DV18_RECOVERY={blend}','-I',str(ROOT/'runtime'),str(ROOT/'csim/recovery_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=True,reverse_fraction=reverse,recovery_blend=blend,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_RECOVERY '+name,flush=True)
write(ROOT/'evidence/recovery_build.json',dict(utc=utc(),builds=builds));(WORK/'recovery_pilot').mkdir()
paths=[ROOT/'native'/n for n in ['recovery_controller.c','recovery_layout.h','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_recovery.c',ROOT/'runtime/mex.h',ROOT/'csim/recovery_simulator.c',ROOT/'config/recovery_guard_v18_protocol.json']
write(ROOT/'evidence/recovery_source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
(ROOT/'tools/recovery_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B18OUT01'),encoding='utf-8')
pilot=(ROOT/'tools/run_early_refined_pilot.py').read_text(encoding='utf-8').replace('early_refined','recovery').replace('planned=37','planned=24').replace('ALL6_EARLY_REFINED','ALL4_RECOVERY');(ROOT/'tools/run_recovery_pilot.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_early_refined_extension.py').read_text(encoding='utf-8').replace('early_refined','recovery');(ROOT/'tools/run_recovery_extension.py').write_text(extension,encoding='utf-8')
