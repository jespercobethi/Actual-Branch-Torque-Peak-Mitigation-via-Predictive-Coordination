from common import *
import subprocess,os
W=Path('C:/Users/xuan1/Documents/B_G1_causal_credit_reserve_20261111_v32');W.mkdir(exist_ok=False);(W/'build').mkdir()
write(ROOT/'config/causal_credit_reserve_v32_protocol.json',dict(utc=utc(),before_outcomes=True,work=str(W),hypothesis='Latepositiveforcecannotreplaceoverloadlostmomentumwhenallcurrentsarealreadycapped. Causallyprechargeafterreceivedcapacityasymmetrywhileloadutilization<.65, rawtasklagsandmovesforward; retainatighterimpulsereserve.',reserve_equivalent_speed_deg_s=[.15,.2],charge_rate_s_inverse=2.,charge_total_cap='0.01*originalnominaltorquescale',charge_target='min(2*newreserve,Jeq*positivecurrentrawtaskvelocityheadroom,originalJeq*maxRate)',current_ceiling='98percentofperbranchmeasuredpastvectorpeak, frozenwhenasymmetricreportfirstarrives; originalactionisneverclampedbythisextra-onlyceiling',disable_charge_after_first_observed_utilization_ge_p8=True,overload_recovery_enabled=[False,True],util_start=.625,original_PG_reserve_parameter_unchanged=True,internal_spending_floor_tightened=True,original_hard_ledger_bounds='[0,Jeq*maxRate] unchanged',hardwarecurrent_voltage_slew_PI_model_reference_and_actual_gates_unchanged=True,no_trueplant_or_future_schedule_or_offlinebaseline=True,maximum_screen=84,maximum_old96extension=96,next_independent_bases_locked=[3398100,3398200,3398300]))
text=(ROOT/'native/final_controller_v25.c').read_text(encoding='utf-8').replace('#include "recovery_layout.h"','#include "credit_reserve_layout.h"').replace('#define PI ','#ifndef V32_RESERVE_DEG\n#define V32_RESERVE_DEG .15\n#endif\n#define PI ',1)
text=text.replace(' double recovery=0,early_util=1e100;',' double recovery=0,early_util=1e100,chargeApplied=0,reserveHigh=0,ceilingMinimum=0;')
old='Allocation base,undamped,chosen;int i,j,W,D,ns,betaBase=ST_COUNT,shapeBase,initial;';assert old in text;text=text.replace(old,'Allocation base,undamped,chosen;int i,j,W,D,ns,reserveState,betaBase=ST_COUNT,shapeBase,initial;')
old='shapeBase=betaBase+W;ns=shapeBase+D+1;';assert old in text;text=text.replace(old,'shapeBase=betaBase+W;reserveState=shapeBase+D+1;ns=reserveState+5;')
anchor=' if(util>=early_util)s[ST_MODE]=1;';assert anchor in text
state=''' if(!s[reserveState+3]){
  for(i=0;i<3;i++)s[reserveState+i]=fmax(s[reserveState+i],hypot(y[6+i],y[9+i]));
  if(early_util<1e50)s[reserveState+3]=1;
 }
 if(s[reserveState+3]&&util>=.8)s[reserveState+4]=1;
 reserveHigh=p[PG_RESERVE_NMS];if(early_util<1e50)reserveHigh=fmax(reserveHigh,J*V32_RESERVE_DEG*PI/180);
 ceilingMinimum=.98*fmin(s[reserveState],fmin(s[reserveState+1],s[reserveState+2]));
''';text=text.replace(anchor,state+anchor)
old='reserve=p[PG_RESERVE_NMS];loTotal=';assert text.count(old)==1;text=text.replace(old,'reserve=reserveHigh;loTotal=')
anchor=' chosen.bounderr=0;';assert text.count(anchor)==1
action=''' if(early_util<1e50&&s[reserveState+3]&&!s[reserveState+4]&&util<.65&&ref[1]>0&&ref[0]>y[12]&&y[13]>=0){
  double rawVref=g1_clip(ref[1]+p[PG_POSITION_GAIN]*(ref[0]-y[12]),-p[PG_MAX_RATE],p[PG_MAX_RATE]);
  double targetCredit=fmin(2*reserveHigh,J*fmax(0,rawVref-v));targetCredit=fmin(targetCredit,J*p[PG_MAX_RATE]);
  double extra=fmin(.01*p[PG_SCALE],2*fmax(0,targetCredit-s[ST_CREDIT]));extra=fmin(extra,(J*p[PG_MAX_RATE]-s[ST_CREDIT])/dt);
  if(extra>1e-6){
   double high[3],low[3],Hcharge[9]={1,0,0,0,1,0,0,0,1},gcharge[3],proposal[3],scale=p[PG_SCALE],oldTotal=chosen.T;
   for(i=0;i<3;i++){
    double ceiling=.98*s[reserveState+i]*p[PG_N+i]*p[PG_KT+i];high[i]=fmax(chosen.U[i],fmin(chosen.hi[i],ceiling))/scale;low[i]=chosen.lo[i]/scale;gcharge[i]=-(chosen.U[i]+chosen.rho[i]*extra)/scale;
   }
   double target=fmin(oldTotal+extra,scale*g1_sum3(high)),begin=seconds_now();
   if(target>oldTotal+1e-6){
    if(!g1_qp3(Hcharge,gcharge,low,high,target/scale,proposal))mexErrMsgIdAndTxt("bcredit:Projection","Causalchargeprojectionfailed");
    for(i=0;i<3;i++)chosen.U[i]=proposal[i]*scale;chosen.T=g1_sum3(chosen.U);chosen.sumerr=fabs(chosen.T-target);chargeApplied=chosen.T-oldTotal;
    double next=s[ST_CREDIT]+dt*chargeApplied;if(next< -1e-7||next>J*p[PG_MAX_RATE]+1e-7)mexErrMsgIdAndTxt("bcredit:Ledger","Originalhardimpulseboundsviolated");s[ST_CREDIT]=g1_clip(next,0,J*p[PG_MAX_RATE]);
    double ca[15],cv[15];prediction(model,x0,-J*zcmd,ca,cv);for(j=0;j<5;j++)for(i=0;i<3;i++){chosen.pred[3*j+i]=ca[3*j+i];for(int k=0;k<3;k++)chosen.pred[3*j+i]+=model[360+9*j+i+3*k]*chosen.U[k];}
   }
   solveTime+=seconds_now()-begin;
  }
 }
''';text=text.replace(anchor,action+anchor)
text=text.replace('d[DG_CREDIT_ACTIVE]=activation>0;','d[DG_CREDIT_ACTIVE]=activation>0||chargeApplied>0;').replace(' d[78]=recovery;d[79]=early_util;',' d[78]=recovery;d[79]=early_util;d[80]=chargeApplied;d[81]=reserveHigh;d[82]=ceilingMinimum;d[83]=s[reserveState+4];')
(ROOT/'native/causal_credit_controller.c').write_text(text,encoding='utf-8');(ROOT/'native/credit_reserve_layout.h').write_text('#include "recovery_layout.h"\n#undef DG_COUNT\n#define DG_COUNT 84\n',encoding='utf-8');(ROOT/'runtime/controller_causal_credit.c').write_text((ROOT/'runtime/controller_final_v25.c').read_text(encoding='utf-8').replace('../native/final_controller_v25.c','../native/causal_credit_controller.c'),encoding='utf-8');(ROOT/'csim/causal_credit_simulator.c').write_text((ROOT/'csim/final_v25_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_final_v25.c','../runtime/controller_causal_credit.c').replace('B26OUT01','B34OUT01'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W/'build/cache'));builds=[]
for reserve in [.15,.2]:
 for recover in [False,True]:
  name=f'credit_d{round(reserve*100)}_r{int(recover)}';exe=W/'build'/(name+'.exe');flags=['-DV17_UTIL=.625','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-DV18_REVERSE=.2',f'-DV18_RECOVERY={int(recover)}','-DV21_MARGIN=.003',f'-DV32_RESERVE_DEG={reserve}'];cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',*flags,'-I',str(ROOT/'runtime'),str(ROOT/'csim/causal_credit_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=True,reserve_deg_s=reserve,recovery_enabled=recover,exe=str(exe),sha256=sha(exe),flags=flags,command=cmd,actual_exit_code=0));print('BUILT_CAUSAL_CREDIT '+name,flush=True)
write(ROOT/'evidence/credit_build.json',dict(utc=utc(),work=str(W),builds=builds));paths=[ROOT/'native'/n for n in ['causal_credit_controller.c','credit_reserve_layout.h','recovery_layout.h','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_causal_credit.c',ROOT/'runtime/mex.h',ROOT/'csim/causal_credit_simulator.c',ROOT/'config/causal_credit_reserve_v32_protocol.json'];write(ROOT/'evidence/credit_source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(q),sha256=sha(q)) for q in paths]));(ROOT/'tools/credit_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B34OUT01'),encoding='utf-8');screen=(ROOT/'tools/screen_capacity_prearm_v30.py').read_text(encoding='utf-8').replace('prearm','credit').replace('planned=126','planned=84');screen=screen.replace("for build in spec['builds']:\n","for build in spec['builds']:\n assert sha(build['exe'])==build['sha256']\n");(ROOT/'tools/screen_causal_credit_v32.py').write_text(screen,encoding='utf-8')
