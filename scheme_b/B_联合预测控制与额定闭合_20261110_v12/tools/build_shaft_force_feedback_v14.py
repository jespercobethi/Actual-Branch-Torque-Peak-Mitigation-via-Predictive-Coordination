from common import *
import subprocess,os,numpy as np
from scipy.io import loadmat
meta=loadmat(Path('E:/B_five_optimization_20261110_v6/inputs_observed96/S001_metadata.mat'),simplify_cells=True);P=meta['cfg']['controller'];BW=float(P['current_bandwidth'])
plan=dict(status='V14_SHAFT_FORCE_FEEDBACK_BEFORE_OUTCOMES',utc=utc(),base='Frozenlead_f1000_p1 (bounded causal load lead and share-protected allocation)',
 estimated_shaft_torque='Existing momentum+elastic-highpass complementary estimate; no true shaft torque sensor or true plant parameters',
 acceleration='Original raw task/governor common acceleration feedback',shaft_target='capacityshare*(Jbeta*a_control+M_est+Bbeta*blade_speed), clipped only to nominal research80kNm target',
 force_request='tau_fused+b*N^2*vrot+J*N^2*a_control+g*(tau_target-tau_fused+c*relative_speed)-2*zeta*wf*J*N^2*relative_speed; g=wf^2*J*N^2/k',
 frequency_scales=[1,1.5],damping_ratios=[.7,1.],action_blends=[.5,1.],activation_blend=True,
 projection='Closest force request inside original cap/slew box and original executed impulse-account total interval',
 new_measurement_or_future_information=False,physical_resources_PI_task_reference_and_ledger_bounds_unchanged=True,
 nominal_stability='Singlebranch idealized force-loop with current-lag cubic Routh diagnostic; not global nonlinear proof',maximum_changed_pilot=48,maximum_observed_extension=768,
 original_all_trajectory_metrics_and_thresholds_unchanged=True,independent_control_seeds_still_locked=True)
write(ROOT/'config/shaft_force_v14_protocol.json',plan)
checks=[]
for scale in [1.,1.5]:
 for damping in [.7,1.]:
  for i in range(3):
   Jm=float(P['J'][i])*float(P['N'][i])**2;k=float(P['k'][i]);c=float(P['c'][i]);bm=float(P['b'][i])*float(P['N'][i])**2;wf=scale*np.sqrt(k/Jm);tau=1/BW
   polynomial=[tau*Jm,Jm+tau*(c+bm),bm+2*damping*wf*Jm,Jm*wf**2];roots=np.roots(polynomial);routh=polynomial[1]*polynomial[2]-polynomial[0]*polynomial[3];assert routh>0 and roots.real.max()<0
   checks.append(dict(scale=scale,damping=damping,branch=i+1,wf_rad_s=float(wf),cubic_coefficients=polynomial,Routh_margin=float(routh),maximum_real_pole=float(roots.real.max())))
write(ROOT/'reports/shaft_force_nominal_pole_diagnostic.json',dict(status='PASS_ALL24_NOMINAL_SINGLEBRANCH_CURRENT_LAG_CUBICS',checks=checks,scope='Blade acceleration treated as exogenous and torque estimate ideal; actual coupled nonlinearity/noise/saturation needs trajectory verification'))
layout='#ifndef V14_FORCE_LAYOUT_H\n#define V14_FORCE_LAYOUT_H\n#include "handoff_layout.h"\n#undef DG_COUNT\n#define DG_COUNT 90\n#define DG_FORCE_DELTA 78\n#define DG_FORCE_RAW 81\n#define DG_FORCE_FUSED 84\n#define DG_FORCE_SHAFT_TOTAL 87\n#define DG_FORCE_ACCEL 88\n#define DG_FORCE_BLEND 89\n#endif\n';(ROOT/'native/force_layout.h').write_text(layout,encoding='utf-8')
text=(V10/'native/load_lead_controller.c').read_text(encoding='utf-8').replace('#include "handoff_layout.h"','#include "force_layout.h"')
text=text.replace('#define PI ','#ifndef V14_SCALE\n#define V14_SCALE 1\n#endif\n#ifndef V14_DAMPING\n#define V14_DAMPING .7\n#endif\n#ifndef V14_BLEND\n#define V14_BLEND 0\n#endif\n#define PI ',1)
anchor=' double leadTargetDelta=0;double compensationBlend;';assert text.count(anchor)==1
text=text.replace(anchor,' double forceDelta[3]={0},forceRaw[3]={0},forceShaft=mxGetNaN(),forceAccel=mxGetNaN(),forceBlend=0;\n'+anchor)
anchor=' alpha=fmax(0,1-fabs(request-undamped.T)';assert text.count(anchor)==1
new='''
 if(V14_BLEND>0&&activation>0&&capSum>1){
  double oldU[3],scale=p[PG_SCALE],Hforce[9]={1,0,0,0,1,0,0,0,1},gforce[3],lo[3],hi[3],proposal[3];
  double priorCredit=s[ST_CREDIT]-dt*(chosen.T-base.T);forceAccel=accel+p[PG_COMMON_WC]*(vref-s[ST_Z1]);forceShaft=p[PG_JBETA]*forceAccel-J*zcmd+p[PG_BBETA]*y[13];
  double maxShare=fmax(chosen.rho[0],fmax(chosen.rho[1],chosen.rho[2]));forceShaft=g1_clip(forceShaft,-p[PG_LIMIT]/maxShare,p[PG_LIMIT]/maxShare);
  for(i=0;i<3;i++){
   oldU[i]=chosen.U[i];double Jm=p[PG_J+i]*p[PG_N+i]*p[PG_N+i],vr=y[3+i]/p[PG_N+i],rel=vr-y[13],wf=V14_SCALE*sqrt(p[PG_K+i]/Jm),gain=V14_SCALE*V14_SCALE;
   forceRaw[i]=fused[i]+p[PG_B+i]*p[PG_N+i]*p[PG_N+i]*vr+Jm*forceAccel+gain*(chosen.rho[i]*forceShaft-fused[i]+p[PG_C+i]*rel)-2*V14_DAMPING*wf*Jm*rel;
   gforce[i]=-forceRaw[i]/scale;lo[i]=chosen.lo[i]/scale;hi[i]=chosen.hi[i]/scale;
  }
  double lower=fmax(base.T-fmax(0,priorCredit-p[PG_RESERVE_NMS])/dt,g1_sum3(chosen.lo));
  double upper=fmin(base.T+(J*p[PG_MAX_RATE]-priorCredit)/dt,g1_sum3(chosen.hi));
  double total=g1_clip(g1_sum3(forceRaw),lower,upper);double start=seconds_now();
  if(!g1_qp3(Hforce,gforce,lo,hi,total/scale,proposal))mexErrMsgIdAndTxt("v14:Projection","Force request projection failed");solveTime+=seconds_now()-start;
  forceBlend=V14_BLEND*activation;for(i=0;i<3;i++){chosen.U[i]=(1-forceBlend)*oldU[i]+forceBlend*proposal[i]*scale;forceDelta[i]=chosen.U[i]-oldU[i];}
  chosen.T=g1_sum3(chosen.U);chosen.sumerr=0;chosen.bounderr=0;for(i=0;i<3;i++)chosen.bounderr=fmax(chosen.bounderr,fmax(chosen.lo[i]-chosen.U[i],chosen.U[i]-chosen.hi[i]));
  double creditNew=priorCredit+dt*(chosen.T-base.T);if(chosen.bounderr>1e-4||creditNew< -1e-7||creditNew>J*p[PG_MAX_RATE]+1e-7)mexErrMsgIdAndTxt("v14:Resource","Original resource/ledger bounds violated");s[ST_CREDIT]=g1_clip(creditNew,0,J*p[PG_MAX_RATE]);
  double heldAt[15],heldAv[15];prediction(model,x0,-J*zcmd,heldAt,heldAv);for(j=0;j<5;j++)for(i=0;i<3;i++){double value=heldAt[3*j+i];for(int k=0;k<3;k++)value+=model[360+9*j+i+3*k]*chosen.U[k];chosen.pred[3*j+i]=value;}
 }
'''
text=text.replace(anchor,new+anchor)
anchor=' s[ST_INITIALIZED]=1;s[ST_STEP]+=1;';assert text.count(anchor)==1
text=text.replace(anchor,' for(i=0;i<3;i++){d[DG_FORCE_DELTA+i]=forceDelta[i];d[DG_FORCE_RAW+i]=forceRaw[i];d[DG_FORCE_FUSED+i]=fused[i];}d[DG_FORCE_SHAFT_TOTAL]=forceShaft;d[DG_FORCE_ACCEL]=forceAccel;d[DG_FORCE_BLEND]=forceBlend;\n'+anchor)
(ROOT/'native/shaft_force_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_shaft_force.c').write_text((V10/'runtime/controller_lead.c').read_text(encoding='utf-8').replace('../native/load_lead_controller.c','../native/shaft_force_controller.c'),encoding='utf-8')
(ROOT/'csim/shaft_force_simulator.c').write_text((V10/'csim/lead_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_lead.c','../runtime/controller_shaft_force.c').replace('B4OUT001','B14OUT01'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_force'));variants=[('force_off',1,.7,0)]+[(f'force_w{round(w*100)}_d{round(d*100)}_b{round(b*100)}',w,d,b) for w in [1,1.5] for d in [.7,1.] for b in [.5,1.]];builds=[]
for name,w,d,b in variants:
 exe=WORK/'build'/(name+'.exe');cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV14_SCALE={w}',f'-DV14_DAMPING={d}',f'-DV14_BLEND={b}','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/shaft_force_simulator.c'),'-o',str(exe)];p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=b>0,frequency_scale=w,damping=d,blend=b,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_FORCE '+name,flush=True)
write(ROOT/'evidence/shaft_force_build.json',dict(utc=utc(),builds=builds));(WORK/'force_pilot').mkdir()
paths=[ROOT/'native'/n for n in ['shaft_force_controller.c','force_layout.h','minimax_peak.h','share_fraction.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_shaft_force.c',ROOT/'runtime/mex.h',ROOT/'csim/shaft_force_simulator.c',ROOT/'config/shaft_force_v14_protocol.json']
write(ROOT/'evidence/shaft_force_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_outputs=True))
(ROOT/'tools/force_binary.py').write_text((OLD/'tools/csim_binary.py').read_text(encoding='utf-8').replace('B4OUT001','B14OUT01'),encoding='utf-8')
pilot=(ROOT/'tools/run_joint_feasible_pilot.py').read_text(encoding='utf-8').replace('from joint_binary import output','from force_binary import output').replace('joint_feasible_source_freeze.json','shaft_force_source_freeze.json').replace('joint_feasible_build.json','shaft_force_build.json').replace("WORK/'pilot_feasible'","WORK/'force_pilot'").replace('joint_feasible_pilot_progress','force_pilot_progress').replace('joint_feasible_processes_partial','force_processes_partial').replace('joint_feasible_off_equivalence','force_off_equivalence').replace('feasible_pilot_','force_pilot_').replace('joint_feasible_pilot_metrics','force_pilot_metrics').replace('joint_feasible_pilot_decisions','force_pilot_decisions').replace('planned=25','planned=49')
old="old=previous_output(Path('E:/B_commonmode_energy_model_20261110_v10/lead_pilot')/(case+'__lead_f1000_p0.bin'))";assert old in pilot;pilot=pilot.replace(old,"old=previous_output(Path('E:/B_commonmode_energy_model_20261110_v10/lead_pilot')/(case+'__lead_f1000_p1.bin'))")
old="row['joint_updates']=int(np.sum(a['packet'][:,79]>0));row['joint_max_iterations']=int(a['packet'][:,79].max());row['joint_max_residual']=float(a['packet'][:,83].max());";assert old in pilot
pilot=pilot.replace(old,"row['force_updates']=int(np.sum(a['packet'][:,89]>0));row['force_delta_peak_Nm']=float(abs(a['packet'][:,78:81]).max());row['force_blend_max']=float(a['packet'][:,89].max());")
pilot=pilot.replace("str(row['joint_updates'])","str(row['force_updates'])")
(ROOT/'tools/run_force_pilot.py').write_text(pilot,encoding='utf-8');print('SHAFT_FORCE_FEEDBACK_FROZEN')
