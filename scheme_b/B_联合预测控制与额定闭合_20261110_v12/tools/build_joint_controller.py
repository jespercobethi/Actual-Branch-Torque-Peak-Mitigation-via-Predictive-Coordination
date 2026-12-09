from common import *
import subprocess,os
assert read(ROOT/'reports/qp5_independent_validation.json')['status']=='PASS200_INDEPENDENT_CONVEX_QP_COMPARISONS_AND_KKT'
layout='''#ifndef V12_MPC_LAYOUT_H
#define V12_MPC_LAYOUT_H
#include "handoff_layout.h"
#undef DG_COUNT
#define DG_COUNT 84
#define DG_PLAN_FUTURE 78
#define DG_MPC_ITERATIONS 79
#define DG_MPC_ACTIVE 80
#define DG_MPC_BEFORE 81
#define DG_MPC_AFTER 82
#define DG_MPC_RESIDUAL 83
#endif
'''
(ROOT/'native/mpc_layout.h').write_text(layout,encoding='utf-8')
source=(V10/'native/load_lead_controller.c').read_text(encoding='utf-8').replace('#include "handoff_layout.h"','#include "mpc_layout.h"')
source=source.replace('#define PI ', '#include "joint_mpc.h"\n#ifndef V12_JOINT\n#define V12_JOINT 1\n#endif\n#define PI ',1)
anchor=' double leadTargetDelta=0;double compensationBlend;';assert source.count(anchor)==1
source=source.replace(anchor,' double planFuture=0,mpcBefore=mxGetNaN(),mpcAfter=mxGetNaN(),mpcResidual=0;int mpcIterations=0,mpcActive=0;\n'+anchor,1)
anchor=' previousVg=s[ST_VG];';assert source.count(anchor)==1
check='''
 if(V12_JOINT&&initial){
  for(i=0;i<35;i++)if(fabs(p[i]-MPC_PARAMETER_SIGNATURE[i])>1e-10*fmax(1,fabs(p[i])))mexErrMsgIdAndTxt("v12:NominalSignature","Nominal parameters require model regeneration");
  for(i=0;i<450;i++)if(fabs(model[i]-MPC_MODEL_SIGNATURE[i])>1e-10*fmax(1,fabs(model[i])))mexErrMsgIdAndTxt("v12:NominalModel","Nominal predictor differs from frozen matrix header");
 }
'''
source=source.replace(anchor,check+anchor)
anchor='  credit=s[ST_CREDIT]+dt*(chosen.T-base.T);';assert source.count(anchor)==1
joint='''
  if(V12_JOINT&&capSum>1){
   double fusedX[11];for(i=0;i<11;i++)fusedX[i]=x0[i];
   for(i=0;i<3;i++)fusedX[i]+=(elastic[i]-s[ST_ELASTIC_LPF+i])/p[PG_K+i];
   MPCProblem q;double optimum[5],dual[128],primal=0,stationarity=0;
   double lower=fmax(loTotal,g1_sum3(chosen.lo)),upper=fmin(hiTotal,g1_sum3(chosen.hi));
   mpc_build(&q,p,model,fusedX,-J*zcmd,ref,chosen.U,chosen.rho,chosen.lo,chosen.hi,cap,lower,upper,s[ST_CREDIT],base.T,maxCredit);
   mpcBefore=q.initial[4]*p[PG_SCALE];mpcAfter=mpcBefore;
   if(mpcBefore>48000){
    double begin=seconds_now();int code=q5_solve(q.H,q.g,q.A,q.b,q.count,q.initial,optimum,dual,&mpcIterations,&mpcActive,&primal,&stationarity);solveTime+=seconds_now()-begin;
    if(code!=1){
     const char*path=getenv("B12_FAILED_QP_PATH");if(path){FILE*exists=fopen(path,"rb");if(exists)fclose(exists);else{FILE*f=fopen(path,"wb");if(f){fwrite("Q5FAIL01",1,8,f);fwrite(&q.count,4,1,f);fwrite(q.H,8,25,f);fwrite(q.g,8,5,f);fwrite(q.A,8,5*q.count,f);fwrite(q.b,8,q.count,f);fwrite(q.initial,8,5,f);fclose(f);}}}
     mexErrMsgIdAndTxt("v12:JointQP","QPfailed code%d",code);
    }
    for(i=0;i<3;i++)chosen.U[i]=optimum[i]*p[PG_SCALE];chosen.T=g1_sum3(chosen.U);chosen.sumerr=0;chosen.bounderr=0;
    for(i=0;i<3;i++)chosen.bounderr=fmax(chosen.bounderr,fmax(chosen.lo[i]-chosen.U[i],chosen.U[i]-chosen.hi[i]));
    if(chosen.bounderr>1e-4||chosen.T<lower-1e-4||chosen.T>upper+1e-4)mexErrMsgIdAndTxt("v12:ActualResource","First executed action violates an original bound");
    planFuture=optimum[3]*p[PG_SCALE];mpcAfter=optimum[4]*p[PG_SCALE];mpcResidual=fmax(primal,stationarity);
    double heldAt[15],heldAv[15];prediction(model,x0,-J*zcmd,heldAt,heldAv);
    for(j=0;j<5;j++)for(i=0;i<3;i++){double value=heldAt[3*j+i];for(int k=0;k<3;k++)value+=model[360+9*j+i+3*k]*chosen.U[k];chosen.pred[3*j+i]=value;}
   }
  }
'''
source=source.replace(anchor,joint+anchor)
anchor=' s[ST_INITIALIZED]=1;s[ST_STEP]+=1;';assert source.count(anchor)==1
source=source.replace(anchor,' d[DG_PLAN_FUTURE]=planFuture;d[DG_MPC_ITERATIONS]=mpcIterations;d[DG_MPC_ACTIVE]=mpcActive;d[DG_MPC_BEFORE]=mpcBefore;d[DG_MPC_AFTER]=mpcAfter;d[DG_MPC_RESIDUAL]=mpcResidual;\n'+anchor)
target=ROOT/'native/joint_controller.c';assert not target.exists();target.write_text(source,encoding='utf-8')
(ROOT/'runtime/controller_joint.c').write_text((V10/'runtime/controller_lead.c').read_text(encoding='utf-8').replace('../native/load_lead_controller.c','../native/joint_controller.c'),encoding='utf-8')
sim=(V10/'csim/lead_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_lead.c','../runtime/controller_joint.c').replace('B4OUT001','B12OUT01');(ROOT/'csim/joint_simulator.c').write_text(sim,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_joint'))
variants=[('joint_off',0,.005,.02)]+[(f'joint_v{round(speed*1000):02d}_r{round(share*100):02d}',1,speed,share) for speed in [.005,.01] for share in [.02,.05]];builds=[]
for name,enabled,speed,share in variants:
 exe=WORK/'build'/(name+'.exe');assert not exe.exists();cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV12_JOINT={enabled}',f'-DV12_SPEED_GUARD={speed}',f'-DV12_SHARE_GROWTH={share}','-DV11_LEAD=1','-DV6_BLEND=0','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/joint_simulator.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(ROOT/'logs'/('compile_'+name+'.log')).write_bytes(p.stdout+p.stderr);assert p.returncode==0,p.stderr.decode(errors='replace')
 builds.append(dict(name=name,enabled=enabled,speed_guard_deg_s=speed,share_growth=share,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT '+name,flush=True)
write(ROOT/'evidence/joint_build.json',dict(utc=utc(),builds=builds))
paths=[ROOT/'native'/n for n in ['joint_controller.c','joint_mpc.h','mpc_layout.h','mpc_nominal.h','qp5.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_joint.c',ROOT/'runtime/mex.h',ROOT/'csim/joint_simulator.c',ROOT/'config/v12_protocol.json']
write(ROOT/'evidence/joint_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_any_control_outcome=True))
parser=(OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B12OUT01');(ROOT/'tools/joint_binary.py').write_text(parser,encoding='utf-8')
write(ROOT/'config/joint_diagnostic_layout.json',dict(output_magic='B12OUT01',diagnostic_count=84,legacy_prefix=78,extra_fields={'78':'planned_future_common_increment_Nm_not_executed','79':'QPiterations','80':'active_constraints','81':'fused_baseline_plan_peak_Nm','82':'fused_two_move_plan_peak_Nm','83':'normalized_QP_residual'},legacy_predictions='Held first action predictions, not two-move plan; retained for policy-specific held-input calibration'))
print('JOINT_CONTROLLER_FROZEN')
