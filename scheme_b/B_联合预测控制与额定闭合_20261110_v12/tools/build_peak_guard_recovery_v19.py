from common import *
import subprocess,os
write(ROOT/'config/peak_guard_recovery_v19_protocol.json',dict(utc=utc(),before_outcomes=True,prior_failure='V18unprotected recovery helped retiredS012 but raised observed oldheavy peaks; retained',
 activation='Only asymmetric CURRENT received capacities: min(report)<.999*max(report). All balanced-capacity tasks follow exactwindowcost.',
 recovery='Same reverse-speed request asV18, now a convex movement toward higher admissible common torque, constrained not to increase the CURRENT originalplan maximum absolute predicted shaft torque and original5percent nominalshare guard.',
 no_true_state_future_schedule_or_offline_baseline=True,prediction_scope='Nominal held-current5nodes and current nominaltorqueestimate; not a nonlinear safety theorem',reverse_fraction=[.25,.4],maximum_blend=[.5,1.],
 original_box_slew_PI_ledger_reference_and_acceptance_unchanged=True,new_holdout_not_opened=True,failed_v17_cases_observed_regression_only=True,old96extension_selection='Only best pilot+explicit observedcounterexample qualified candidate by representative stress reduction; maxone96extension in this round',maximum_pilot=24,maximum_observed_counterexample_runs=8,maximum_old96extension=96))
text=(ROOT/'native/recovery_controller.c').read_text(encoding='utf-8')
text=text.replace("for(i=0;i<3;i++)if(reported[i]<.999*p[PG_IMAX+i])early_util=V17_UTIL;","if(fmin(reported[0],fmin(reported[1],reported[2]))<.999*fmax(reported[0],fmax(reported[1],reported[2])))early_util=V17_UTIL;")
start=text.index('  if(V18_RECOVERY>0&&(ref[1]>0||ref[0]>y[12])){');end=text.index('  {double start=seconds_now();allocate(shaped',start);text=text[:start]+text[end:]
anchor=' alpha=fmax(0,1-fabs(request-undamped.T)';assert text.count(anchor)==1
new='''
 if(V18_RECOVERY>0&&activation>0&&(ref[1]>0||ref[0]>y[12])){
  double wanted=V18_RECOVERY*g1_clip((-y[13]-V18_REVERSE*p[PG_MAX_RATE])/(.05*p[PG_MAX_RATE]),0,1);
  if(wanted>0){
   double priorCredit=s[ST_CREDIT]-dt*(chosen.T-base.T),maximum=fmax(fabs(s[ST_TAU]),fmax(fabs(s[ST_TAU+1]),fabs(s[ST_TAU+2])));
   double target=fmin(g1_sum3(chosen.hi),base.T+(J*p[PG_MAX_RATE]-priorCredit)/dt);Allocation proposal;double begin=seconds_now();
   allocate(target,s+ST_PREVIOUS_U,cap,p,model,at,av,&proposal);
   double direction[15],residual[15],shareDirection[15];
   for(j=0;j<15;j++){maximum=fmax(maximum,fabs(chosen.pred[j]));direction[j]=proposal.pred[j]-chosen.pred[j];}
   recovery=wanted;
   for(j=0;j<15;j++){
    if(direction[j]>0)recovery=fmin(recovery,(maximum-chosen.pred[j])/direction[j]);
    else if(direction[j]<0)recovery=fmin(recovery,(-maximum-chosen.pred[j])/direction[j]);
   }
   for(j=0;j<5;j++){
    double total0=chosen.pred[3*j]+chosen.pred[3*j+1]+chosen.pred[3*j+2],totalD=direction[3*j]+direction[3*j+1]+direction[3*j+2];
    for(i=0;i<3;i++){residual[3*j+i]=(chosen.pred[3*j+i]-chosen.rho[i]*total0)/p[PG_SCALE];shareDirection[3*j+i]=(direction[3*j+i]-chosen.rho[i]*totalD)/p[PG_SCALE];}
   }
   recovery=v7_share_fraction(residual,shareDirection,15,.05,g1_clip(recovery,0,wanted));
   for(i=0;i<3;i++)chosen.U[i]+=recovery*(proposal.U[i]-chosen.U[i]);
   for(j=0;j<15;j++)chosen.pred[j]+=recovery*direction[j];chosen.T=g1_sum3(chosen.U);chosen.sumerr=0;
   double nextCredit=priorCredit+dt*(chosen.T-base.T);if(nextCredit< -1e-7||nextCredit>J*p[PG_MAX_RATE]+1e-7)mexErrMsgIdAndTxt("v19:Ledger","Originalexecutedcreditbounds");s[ST_CREDIT]=g1_clip(nextCredit,0,J*p[PG_MAX_RATE]);solveTime+=seconds_now()-begin;
  }
 }
''';text=text.replace(anchor,new+anchor)
(ROOT/'native/peak_guard_recovery_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_peak_guard_recovery.c').write_text((ROOT/'runtime/controller_recovery.c').read_text(encoding='utf-8').replace('../native/recovery_controller.c','../native/peak_guard_recovery_controller.c'),encoding='utf-8')
(ROOT/'csim/peak_guard_recovery_simulator.c').write_text((ROOT/'csim/recovery_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_recovery.c','../runtime/controller_peak_guard_recovery.c').replace('B18OUT01','B19OUT01'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_peak_guard'));builds=[]
for reverse in [.25,.4]:
 for blend in [.5,1.]:
  name=f'peakguard_r{round(reverse*100)}_b{round(blend*100)}';exe=WORK/'build'/(name+'.exe');cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-DV17_UTIL=.675','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0',f'-DV18_REVERSE={reverse}',f'-DV18_RECOVERY={blend}','-I',str(ROOT/'runtime'),str(ROOT/'csim/peak_guard_recovery_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=True,reverse_fraction=reverse,recovery_blend=blend,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_PEAKGUARD '+name,flush=True)
write(ROOT/'evidence/peakguard_build.json',dict(utc=utc(),builds=builds));(WORK/'peakguard_pilot').mkdir()
paths=[ROOT/'native'/n for n in ['peak_guard_recovery_controller.c','recovery_layout.h','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_peak_guard_recovery.c',ROOT/'runtime/mex.h',ROOT/'csim/peak_guard_recovery_simulator.c',ROOT/'config/peak_guard_recovery_v19_protocol.json']
write(ROOT/'evidence/peakguard_source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]));(ROOT/'tools/peakguard_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B19OUT01'),encoding='utf-8')
pilot=(ROOT/'tools/run_recovery_pilot.py').read_text(encoding='utf-8').replace('recovery','peakguard').replace('ALL4_RECOVERY','ALL4_PEAKGUARD');(ROOT/'tools/run_peakguard_pilot.py').write_text(pilot,encoding='utf-8')
counter=(ROOT/'tools/regress_v17_counterexamples.py').read_text(encoding='utf-8').replace('recovery','peakguard');(ROOT/'tools/regress_v17_peakguard_counterexamples.py').write_text(counter,encoding='utf-8')
