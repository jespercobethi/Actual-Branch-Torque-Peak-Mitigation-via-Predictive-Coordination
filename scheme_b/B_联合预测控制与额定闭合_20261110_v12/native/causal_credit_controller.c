#include "mex.h"
#include <math.h>
#include <windows.h>
#include "credit_reserve_layout.h"
#include "qp_core.h"
#include "minimax_peak.h"
#include "share_fraction.h"
#ifndef V7_SHARE_ALLOW
#define V7_SHARE_ALLOW 0
#endif
#ifndef V6_BLEND
#define V6_BLEND 0
#endif
#ifndef V6_FUSED
#define V6_FUSED 0
#endif
#ifndef V11_LEAD
#define V11_LEAD 0
#endif
#ifndef V17_UTIL
#define V17_UTIL .85
#endif
#ifndef V17_CHARGE
#define V17_CHARGE 0
#endif
#ifndef V18_REVERSE
#define V18_REVERSE .25
#endif
#ifndef V18_RECOVERY
#define V18_RECOVERY 0
#endif
#ifndef V21_MARGIN
#define V21_MARGIN .0025
#endif
#ifndef V32_RESERVE_DEG
#define V32_RESERVE_DEG .15
#endif
#define PI 3.1415926535897932384626433832795
typedef struct {double lo[3],hi[3],rho[3],U[3],pred[15],T,relaxed[3],sumerr,bounderr;} Allocation;
static double seconds_now(void){LARGE_INTEGER c,f;QueryPerformanceCounter(&c);QueryPerformanceFrequency(&f);return (double)c.QuadPart/(double)f.QuadPart;}
static void prediction(const double*model,const double*x,double M,double*at,double*av){
 int i,j;for(i=0;i<15;i++){at[i]=model[330+i]*M;av[i]=model[345+i]*M;for(j=0;j<11;j++){at[i]+=model[i+15*j]*x[j];av[i]+=model[165+i+15*j]*x[j];}}
}
static void allocate(double request,const double*previous,const double*cap,const double*p,const double*model,const double*at,const double*av,Allocation*a){
 double H[9]={0},g[3],ln[3],un[3],uu[3],sumcap=g1_sum3(cap),scale=p[PG_SCALE];int i,j,k,l;
 for(i=0;i<3;i++){
  a->lo[i]=fmax(-cap[i],previous[i]-p[PG_SLEW+i]*p[PG_DT]);a->hi[i]=fmin(cap[i],previous[i]+p[PG_SLEW+i]*p[PG_DT]);
  a->relaxed[i]=a->lo[i]>a->hi[i];if(a->relaxed[i])a->lo[i]=a->hi[i]=g1_clip(previous[i],-cap[i],cap[i]);
  a->rho[i]=sumcap>0?cap[i]/sumcap:0;ln[i]=a->lo[i]/scale;un[i]=a->hi[i]/scale;
 }
 a->T=g1_clip(request,g1_sum3(a->lo),g1_sum3(a->hi));
 for(i=0;i<3;i++){H[i+3*i]=p[PG_SHARE_W]+p[PG_MOVE_W]*p[PG_USE_MOVEMENT];g[i]=-p[PG_SHARE_W]*a->rho[i]*a->T/scale-p[PG_MOVE_W]*p[PG_USE_MOVEMENT]*previous[i]/scale;}
 for(j=0;j<5;j++){
  double Tm[9],Q[9],aa[3],bb[3],sat=at[3*j]+at[3*j+1]+at[3*j+2],sav=av[3*j]+av[3*j+1]+av[3*j+2];
  for(i=0;i<3;i++){aa[i]=(at[3*j+i]-a->rho[i]*sat)/scale;bb[i]=(av[3*j+i]-sav/3)/p[PG_VELOCITY_SCALE];}
  for(k=0;k<3;k++){
   const double*bt=model+360+9*j;const double*bv=model+405+9*j;
   double st=bt[3*k]+bt[3*k+1]+bt[3*k+2],sv=bv[3*k]+bv[3*k+1]+bv[3*k+2];
   for(i=0;i<3;i++){Tm[i+3*k]=bt[i+3*k]-a->rho[i]*st;Q[i+3*k]=(bv[i+3*k]-sv/3)*scale/p[PG_VELOCITY_SCALE];}
  }
  for(k=0;k<3;k++){
   double t=0,v=0;for(i=0;i<3;i++){t+=Tm[i+3*k]*aa[i];v+=Q[i+3*k]*bb[i];}g[k]+=.2*(p[PG_TORQUE_W]*t+p[PG_VELOCITY_W]*v);
   for(l=0;l<3;l++){t=0;v=0;for(i=0;i<3;i++){t+=Tm[i+3*k]*Tm[i+3*l];v+=Q[i+3*k]*Q[i+3*l];}H[k+3*l]+=.2*(p[PG_TORQUE_W]*t+p[PG_VELOCITY_W]*v);}
  }
 }
 if(!g1_qp3(H,g,ln,un,a->T/scale,uu))mexErrMsgIdAndTxt("g1native:QP","No feasible native QP optimum.");
 a->sumerr=0;a->bounderr=0;
 for(i=0;i<3;i++){a->U[i]=uu[i]*scale;a->sumerr+=a->U[i];a->bounderr=fmax(a->bounderr,fmax(a->lo[i]-a->U[i],a->U[i]-a->hi[i]));}
 a->sumerr=fabs(a->sumerr-a->T);
 for(j=0;j<5;j++)for(i=0;i<3;i++){double v=at[3*j+i];for(k=0;k<3;k++)v+=model[360+9*j+i+3*k]*a->U[k];a->pred[3*j+i]=v;}
 if(a->sumerr>1e-4||a->bounderr>1e-4)mexErrMsgIdAndTxt("g1native:QPResidual","Native allocation violates constraints.");
}
__declspec(dllexport) void mexFunction(int nlhs,mxArray*plhs[],int nrhs,const mxArray*prhs[]){
 const double*y,*ref,*reported,*p,*model,*old;double *s,*d,*iq;
 double dt,J,mm[3],v,Ua[3],mom[3],force[3],elastic[3],friction,cap[3],capSum,previousVg,activation,accelEst;
 double fused[3],rawload,support,util,vgTarget,vg,accel,vref,baseRequest,zcmd,request,x0[11],at0[15],av0[15],at[15],av[15],rawCap,shaped,alpha,solveTime=0;
 double recovery=0,early_util=1e100,chargeApplied=0,reserveHigh=0,ceilingMinimum=0;
 double leadTargetDelta=0;double compensationBlend;double shapeK,maxCredit,reserve,loTotal,hiTotal,credit,delta[3],vectorMax=0,totalDelta,nominalExcess=0,consistency,slowSupport,rawerr,speed;
 Allocation base,undamped,chosen;int i,j,W,D,ns,reserveState,betaBase=ST_COUNT,shapeBase,initial;
 if(nrhs!=6||nlhs!=3)mexErrMsgIdAndTxt("g1native:Arguments","y,reference,reported,parameters,model,state -> iq,state,diagnostics.");
 for(i=0;i<6;i++)if(!mxIsDouble(prhs[i])||mxIsComplex(prhs[i])||mxIsSparse(prhs[i]))mexErrMsgIdAndTxt("g1native:Type","Dense real double inputs required.");
 if(mxGetNumberOfElements(prhs[0])!=14||mxGetNumberOfElements(prhs[1])!=2||mxGetNumberOfElements(prhs[2])!=3||mxGetNumberOfElements(prhs[3])!=PG_COUNT||mxGetNumberOfElements(prhs[4])!=450)mexErrMsgIdAndTxt("g1native:Size","Fixed three-motor five-node interface mismatch.");
 y=mxGetPr(prhs[0]);ref=mxGetPr(prhs[1]);reported=mxGetPr(prhs[2]);p=mxGetPr(prhs[3]);model=mxGetPr(prhs[4]);
 for(i=0;i<PG_COUNT;i++)if(!mxIsFinite(p[i]))mexErrMsgIdAndTxt("g1native:Finite","Nonfinite nominal parameter.");
 for(i=0;i<450;i++)if(!mxIsFinite(model[i]))mexErrMsgIdAndTxt("g1native:Finite","Nonfinite fixed propagation matrix.");
 for(i=0;i<2;i++)if(!mxIsFinite(ref[i]))mexErrMsgIdAndTxt("g1native:Finite","Nonfinite raw task reference.");
 for(i=0;i<14;i++)if(!mxIsFinite(y[i]))mexErrMsgIdAndTxt("g1native:Finite","Nonfinite measurement.");
 for(i=0;i<3;i++)if(!mxIsFinite(reported[i])||reported[i]<0||p[PG_N+i]<=0||p[PG_KT+i]<=0||p[PG_K+i]<=0)mexErrMsgIdAndTxt("g1native:Bounds","Invalid received capacity/nominal motor values.");
 W=(int)p[PG_BETA_WINDOW];D=(int)p[PG_SHAPE_DELAY];if(W<1||W>20||D<1||D>500||p[PG_BETA_WINDOW]!=W||p[PG_SHAPE_DELAY]!=D||p[PG_NODES]!=5||p[PG_DT]<=0||p[PG_JEQ]<=0||p[PG_SCALE]<=0||p[PG_ACT_RAMP]<=0||p[PG_GOV_RECOVERY]<=0||p[PG_VELOCITY_SCALE]<=0)mexErrMsgIdAndTxt("g1native:Contract","Unsupported fixed-model dimensions or gain.");
 shapeBase=betaBase+W;reserveState=shapeBase+D+1;ns=reserveState+5;
 if(mxGetNumberOfElements(prhs[5])!=0&&mxGetNumberOfElements(prhs[5])!=(mwSize)ns)mexErrMsgIdAndTxt("g1native:State","State size mismatch.");
 plhs[0]=mxCreateDoubleMatrix(1,3,mxREAL);plhs[1]=mxCreateDoubleMatrix(ns,1,mxREAL);plhs[2]=mxCreateDoubleMatrix(DG_COUNT,1,mxREAL);
 iq=mxGetPr(plhs[0]);s=mxGetPr(plhs[1]);d=mxGetPr(plhs[2]);old=mxGetPr(prhs[5]);
 if(mxGetNumberOfElements(prhs[5]))for(i=0;i<ns;i++){if(!mxIsFinite(old[i]))mexErrMsgIdAndTxt("g1native:State","Nonfinite controller state.");s[i]=old[i];}
 dt=p[PG_DT];J=p[PG_JEQ];friction=p[PG_BBETA]*y[13];v=p[PG_JBETA]*y[13];
 for(i=0;i<3;i++){
  mm[i]=p[PG_J+i]*p[PG_N+i]*p[PG_N+i];mom[i]=p[PG_J+i]*p[PG_N+i]*y[3+i];v+=mom[i];
  Ua[i]=p[PG_N+i]*1.5*p[PG_POLES]*(p[PG_PSI+i]*y[9+i]+(p[PG_LD+i]-p[PG_LQ+i])*y[6+i]*y[9+i]);
  force[i]=Ua[i]-p[PG_B+i]*p[PG_N+i]*y[3+i];friction+=p[PG_B+i]*p[PG_N+i]*y[3+i];
  elastic[i]=p[PG_K+i]*(y[i]/p[PG_N+i]-y[12])+p[PG_C+i]*(y[3+i]/p[PG_N+i]-y[13]);
  cap[i]=reported[i]*p[PG_N+i]*p[PG_KT+i];
 }
 v/=J;capSum=g1_sum3(cap);initial=s[ST_INITIALIZED]==0;
 if(initial){s[ST_Z1]=v;s[ST_Z2]=0;s[ST_BETA_G]=y[12];s[ST_VG]=0;s[ST_AUTHORITY]=1;for(i=0;i<3;i++){s[ST_OBSERVER_P+i]=mom[i];s[ST_OBSERVER_F+i]=force[i];s[ST_TAU+i]=elastic[i];s[ST_ELASTIC_LPF+i]=elastic[i];}for(i=0;i<W;i++)s[betaBase+i]=y[13];}
 previousVg=s[ST_VG];
 if(!initial)for(i=0;i<3;i++){
  s[ST_TAU+i]=p[PG_ALPHA_OBS]*s[ST_TAU+i]+(1-p[PG_ALPHA_OBS])*(force[i]+s[ST_OBSERVER_F+i])/2-p[PG_MOM_GAIN]*(mom[i]-s[ST_OBSERVER_P+i]);
  s[ST_OBSERVER_P+i]=mom[i];s[ST_OBSERVER_F+i]=force[i];
 }
 {double innovation=v-s[ST_Z1];s[ST_Z1]+=dt*(s[ST_Z2]+(g1_sum3(Ua)-friction)/J+2*p[PG_COMMON_WO]*innovation);s[ST_Z2]+=dt*p[PG_COMMON_WO]*p[PG_COMMON_WO]*innovation;}
 accelEst=(y[13]-s[betaBase+W-1])/(W*dt);for(i=W-1;i>0;i--)s[betaBase+i]=s[betaBase+i-1];s[betaBase]=y[13];
 for(i=0;i<3;i++){s[ST_ELASTIC_LPF+i]=p[PG_ALPHA_OBS]*s[ST_ELASTIC_LPF+i]+(1-p[PG_ALPHA_OBS])*elastic[i];fused[i]=s[ST_TAU+i]+elastic[i]-s[ST_ELASTIC_LPF+i];}
 rawload=g1_sum3(fused)-p[PG_JBETA]*accelEst-p[PG_BBETA]*y[13];s[ST_LOAD_LPF]=p[PG_ALPHA_LOAD]*s[ST_LOAD_LPF]+(1-p[PG_ALPHA_LOAD])*rawload;
 support=s[ST_LOAD_LPF]+friction;util=fabs(support)/fmax(capSum,1);
 if(fmin(reported[0],fmin(reported[1],reported[2]))<.999*fmax(reported[0],fmax(reported[1],reported[2])))early_util=V17_UTIL;
 if(!s[reserveState+3]){
  for(i=0;i<3;i++)s[reserveState+i]=fmax(s[reserveState+i],hypot(y[6+i],y[9+i]));
  if(early_util<1e50)s[reserveState+3]=1;
 }
 if(s[reserveState+3]&&util>=.8)s[reserveState+4]=1;
 reserveHigh=p[PG_RESERVE_NMS];if(early_util<1e50)reserveHigh=fmax(reserveHigh,J*V32_RESERVE_DEG*PI/180);
 ceilingMinimum=.98*fmin(s[reserveState],fmin(s[reserveState+1],s[reserveState+2]));
 if(util>=early_util)s[ST_MODE]=1;else if(util<=early_util-.1)s[ST_MODE]=0;
 s[ST_ACTIVATION]+=g1_clip(s[ST_MODE]-s[ST_ACTIVATION],-dt/p[PG_ACT_RAMP],dt/p[PG_ACT_RAMP]);activation=g1_clip(s[ST_ACTIVATION],0,1);
 if(activation>=1-1e-12)s[ST_HANDOFF_ARMED]=1;
 compensationBlend=activation;
 if(s[ST_HANDOFF_ARMED])compensationBlend=fmax(activation,g1_clip(fabs(s[ST_LOAD_LPF]+J*s[ST_Z2])/(p[PG_HANDOFF_FRACTION]*fmax(capSum,1)),0,1));
 {double authority=p[PG_USE_AW]?s[ST_AUTHORITY]:1;vgTarget=authority*g1_clip(ref[1]+p[PG_GOV_GAIN]*(ref[0]-s[ST_BETA_G]),-p[PG_MAX_RATE],p[PG_MAX_RATE]);vg=s[ST_VG]+g1_clip(vgTarget-s[ST_VG],-p[PG_GOV_ACCEL]*dt,p[PG_GOV_ACCEL]*dt);s[ST_BETA_G]+=dt*vg;if(p[PG_USE_AW])s[ST_BETA_G]+=dt*p[PG_GOV_GAIN]*(1-authority)*(y[12]-s[ST_BETA_G]);}
 accel=(vg-s[ST_VG])/dt;s[ST_VG]=vg;vref=g1_clip(vg+p[PG_POSITION_GAIN]*(s[ST_BETA_G]-y[12]),-p[PG_MAX_RATE],p[PG_MAX_RATE]);
 baseRequest=J*(accel+p[PG_COMMON_WC]*(vref-s[ST_Z1])-s[ST_Z2])+friction;
 zcmd=s[ST_Z2]+compensationBlend*(-s[ST_LOAD_LPF]/J-s[ST_Z2]);request=J*(accel+p[PG_COMMON_WC]*(vref-s[ST_Z1])-zcmd)+friction;
 for(i=0;i<3;i++){x0[i]=y[12]+(s[ST_TAU+i]-p[PG_C+i]*(y[3+i]/p[PG_N+i]-y[13]))/p[PG_K+i];x0[4+i]=y[3+i]/p[PG_N+i];x0[8+i]=Ua[i];}x0[3]=y[12];x0[7]=y[13];
 prediction(model,x0,-J*s[ST_Z2],at0,av0);
 {double start=seconds_now();allocate(baseRequest,s+ST_PREVIOUS_U,cap,p,model,at0,av0,&base);solveTime+=seconds_now()-start;}
 if(compensationBlend==0)undamped=base;
 else{prediction(model,x0,-J*zcmd,at,av);{double start=seconds_now();allocate(request,s+ST_PREVIOUS_U,cap,p,model,at,av,&undamped);solveTime+=seconds_now()-start;}}
 if(initial)for(i=0;i<=D;i++)s[shapeBase+i]=base.T;
 rawCap=g1_clip(request,-capSum,capSum);for(i=D;i>0;i--)s[shapeBase+i]=s[shapeBase+i-1];s[shapeBase]=rawCap;
 if(activation==0)chosen=undamped;
 else{
  shapeK=p[PG_SHAPE_K];shaped=(s[shapeBase]+shapeK*s[shapeBase+D])/(1+shapeK);shaped=(1-activation)*base.T+activation*shaped;
  maxCredit=J*p[PG_MAX_RATE];reserve=reserveHigh;loTotal=base.T-fmax(0,s[ST_CREDIT]-reserve)/dt;hiTotal=base.T+(maxCredit-s[ST_CREDIT])/dt;
  if(V17_CHARGE>0){
   double maximumEstimate=fmax(fabs(fused[0]),fmax(fabs(fused[1]),fabs(fused[2])));
   double desiredCredit=fmin(.1*maxCredit,J*fmax(0,vref-y[13]));
   if(maximumEstimate<.8*p[PG_LIMIT])shaped+=activation*V17_CHARGE*fmax(0,desiredCredit-s[ST_CREDIT]);
  }
  if(V11_LEAD>0){
   double oldTarget=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));
   shaped+=activation*V11_LEAD*(rawload-s[ST_LOAD_LPF]);
   shaped=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));leadTargetDelta=shaped-oldTarget;
  }else{shaped=g1_clip(shaped,loTotal,hiTotal);shaped=g1_clip(shaped,g1_sum3(base.lo),g1_sum3(base.hi));}
  {double start=seconds_now();allocate(shaped,s+ST_PREVIOUS_U,cap,p,model,at,av,&chosen);solveTime+=seconds_now()-start;}
  credit=s[ST_CREDIT]+dt*(chosen.T-base.T);if(credit<-1e-7||credit>maxCredit+1e-7)mexErrMsgIdAndTxt("g1native:Credit","Nominal command impulse account violated.");s[ST_CREDIT]=g1_clip(credit,0,maxCredit);
 }

 if(V6_BLEND>0&&early_util<1e50){
  double vx[11],va[15],vv[15],candidate[3],peak;for(i=0;i<11;i++)vx[i]=x0[i];
  for(i=0;i<3;i++)vx[i]+=V6_FUSED*(elastic[i]-s[ST_ELASTIC_LPF+i])/p[PG_K+i];
  prediction(model,vx,-J*zcmd,va,vv);
  if(v6_predicted_peak(va,model,chosen.U)>48000){
   double begin=seconds_now();
   if(!v6_minimax(chosen.lo,chosen.hi,chosen.T,va,model,p[PG_SCALE],chosen.U,candidate,&peak))mexErrMsgIdAndTxt("v6:Minimax","Polygon feasibility failed");

   double residual[15],direction[15],guardBlend=V6_BLEND;
   for(j=0;j<5;j++){
    double oldTorque[3],change[3],sumOld=0,sumChange=0;
    for(i=0;i<3;i++){
     oldTorque[i]=va[3*j+i];change[i]=0;
     for(int k=0;k<3;k++){oldTorque[i]+=model[360+9*j+i+3*k]*chosen.U[k];change[i]+=model[360+9*j+i+3*k]*(candidate[k]-chosen.U[k]);}
     sumOld+=oldTorque[i];sumChange+=change[i];
    }
    for(i=0;i<3;i++){residual[3*j+i]=(oldTorque[i]-chosen.rho[i]*sumOld)/p[PG_SCALE];direction[3*j+i]=(change[i]-chosen.rho[i]*sumChange)/p[PG_SCALE];}
   }
   guardBlend=v7_share_fraction(residual,direction,15,V7_SHARE_ALLOW,V6_BLEND);
   for(i=0;i<3;i++)chosen.U[i]=(1-guardBlend)*chosen.U[i]+guardBlend*candidate[i];

   chosen.sumerr=fabs(g1_sum3(chosen.U)-chosen.T);chosen.bounderr=0;
   for(i=0;i<3;i++)chosen.bounderr=fmax(chosen.bounderr,fmax(chosen.lo[i]-chosen.U[i],chosen.U[i]-chosen.hi[i]));
   if(chosen.sumerr>1e-4||chosen.bounderr>1e-4)mexErrMsgIdAndTxt("v6:Residual","Resource constraints violated");
   prediction(model,x0,-J*zcmd,va,vv);
   for(j=0;j<5;j++)for(i=0;i<3;i++){double value=va[3*j+i];for(int k=0;k<3;k++)value+=model[360+9*j+i+3*k]*chosen.U[k];chosen.pred[3*j+i]=value;}
   solveTime+=seconds_now()-begin;
  }
 }

 if(V18_RECOVERY>0&&activation>0&&(ref[1]>0||ref[0]>y[12])){
  double wanted=V18_RECOVERY*g1_clip((-y[13]-V18_REVERSE*p[PG_MAX_RATE])/(.05*p[PG_MAX_RATE]),0,1);
  if(wanted>0){
   double priorCredit=s[ST_CREDIT]-dt*(chosen.T-base.T),maximum=fmax(fabs(s[ST_TAU]),fmax(fabs(s[ST_TAU+1]),fabs(s[ST_TAU+2])));
   double target=fmin(g1_sum3(chosen.hi),base.T+(J*p[PG_MAX_RATE]-priorCredit)/dt);Allocation proposal;double begin=seconds_now();
   allocate(target,s+ST_PREVIOUS_U,cap,p,model,at,av,&proposal);
   double direction[15],residual[15],shareDirection[15];
   for(j=0;j<15;j++){maximum=fmax(maximum,fabs(chosen.pred[j]));direction[j]=proposal.pred[j]-chosen.pred[j];}
   maximum*=1+V21_MARGIN;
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
 if(early_util<1e50&&s[reserveState+3]&&!s[reserveState+4]&&util<.65&&ref[1]>0&&ref[0]>y[12]&&y[13]>=0){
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
 chosen.bounderr=0;for(i=0;i<3;i++)chosen.bounderr=fmax(chosen.bounderr,fmax(chosen.lo[i]-chosen.U[i],chosen.U[i]-chosen.hi[i]));
 if(chosen.bounderr>1e-4)mexErrMsgIdAndTxt("bfinal:ResourceAudit","Executedcommandoutsideoriginalboxorslew");
 alpha=fmax(0,1-fabs(request-undamped.T)/fmax(fabs(request),100));s[ST_AUTHORITY]+=dt/p[PG_GOV_RECOVERY]*(alpha-s[ST_AUTHORITY]);
 for(i=0;i<3;i++){iq[i]=chosen.U[i]/(p[PG_N+i]*p[PG_KT+i]);delta[i]=chosen.U[i]-base.U[i];vectorMax=fmax(vectorMax,fabs(delta[i]));}
 totalDelta=g1_sum3(delta);for(i=0;i<15;i++)nominalExcess=fmax(nominalExcess,fabs(chosen.pred[i])-p[PG_LIMIT]);
 consistency=initial?mxGetNaN():0;if(!initial)for(i=0;i<3;i++)consistency=fmax(consistency,fabs(s[ST_TAU+i]-s[ST_PREVIOUS_PRED+i]));
 slowSupport=-J*s[ST_Z2]+friction;rawerr=fabs(ref[0]-y[12])*180/PI;speed=y[13]*180/PI;
 for(i=0;i<3;i++){
  d[DG_U+i]=chosen.U[i];d[DG_TAUHAT+i]=s[ST_TAU+i];d[DG_RHO+i]=chosen.rho[i];d[DG_SLEW_RELAXED+i]=chosen.relaxed[i];d[DG_DELTA_U+i]=delta[i];d[DG_TAU_TERMINAL+i]=chosen.pred[12+i];
  d[DG_CURRENT_EST_EXCESS]=fmax(d[DG_CURRENT_EST_EXCESS],fabs(s[ST_TAU+i])-p[PG_LIMIT]);s[ST_PREVIOUS_U+i]=chosen.U[i];s[ST_PREVIOUS_PRED+i]=chosen.pred[i];
 }
 for(i=0;i<15;i++)d[DG_PREDICTIONS+i]=chosen.pred[i];
 d[DG_VREF]=vref;d[DG_REQUEST]=request;d[DG_TOTAL]=g1_sum3(chosen.U);d[DG_SHORTFALL]=request-d[DG_TOTAL];d[DG_SUM_RESIDUAL]=chosen.sumerr;d[DG_BOUND_VIOLATION]=chosen.bounderr;
 d[DG_BETA_G]=s[ST_BETA_G];d[DG_AUTHORITY]=s[ST_AUTHORITY];d[DG_Z2]=s[ST_Z2];
 d[DG_CONTEXT]=1+(fabs(slowSupport)/fmax(capSum,1)>p[PG_GUARD_UTIL]||rawerr>p[PG_GUARD_ERROR]||y[13]<-p[PG_GUARD_REVERSE_RAD]);
 d[DG_RAW_ERROR_DEG]=rawerr;d[DG_SPEED_DEG_S]=speed;d[DG_SLOW_SUPPORT]=slowSupport;d[DG_CAPACITY_SUM]=capSum;d[DG_SLOW_UTIL]=fabs(slowSupport)/fmax(capSum,1);d[DG_CONSISTENCY]=consistency;
 d[DG_VG]=vg;d[DG_ACCEL]=(vg-previousVg)/dt;d[DG_CANDIDATE_TOTAL]=d[DG_TOTAL];d[DG_BASE_TOTAL]=g1_sum3(base.U);d[DG_ACTIVATION]=activation;
 d[DG_VECTOR_INTERVENED]=vectorMax>p[PG_VECTOR_TOL];d[DG_TOTAL_INTERVENED]=fabs(totalDelta)>p[PG_TOTAL_TOL];d[DG_VECTOR_MAX]=vectorMax;d[DG_DELTA_TOTAL]=totalDelta;
 d[DG_NOMINAL_EXCESS]=nominalExcess;d[DG_SATISFIED]=nominalExcess<=p[PG_OUTPUT_TOL];d[DG_CHECKED_COUNT]=30;d[DG_FAST_SUPPORT]=support;d[DG_BASE_REQUEST]=baseRequest;d[DG_NEW_REQUEST]=request;
 d[DG_SHAPE_DELAY_S]=D*dt;d[DG_SHAPED_TARGET]=chosen.T;d[DG_CREDIT]=s[ST_CREDIT];d[DG_RAW_CAP_TOTAL]=rawCap;d[DG_BLADE_ACCEL]=accelEst;d[DG_BLADE_LOAD]=s[ST_LOAD_LPF];d[DG_SOLVE_SECONDS]=solveTime;
 for(i=0;i<3;i++)d[DG_DAMPING+i]=leadTargetDelta*chosen.rho[i];
 d[DG_COMP_BLEND]=compensationBlend;d[DG_PREDICTOR_LOAD]=-J*zcmd;d[DG_CREDIT_ACTIVE]=activation>0||chargeApplied>0;
 d[78]=recovery;d[79]=early_util;d[80]=chargeApplied;d[81]=reserveHigh;d[82]=ceilingMinimum;d[83]=s[reserveState+4];
 s[ST_INITIALIZED]=1;s[ST_STEP]+=1;
 for(i=0;i<3;i++)if(!mxIsFinite(iq[i]))mexErrMsgIdAndTxt("g1native:Nonfinite","Nonfinite command.");
}
