#ifndef V12_JOINT_MPC_H
#define V12_JOINT_MPC_H
#include "qp5_feasible.h"
#include "mpc_nominal.h"
#ifndef V12_SPEED_GUARD
#define V12_SPEED_GUARD .005
#endif
#ifndef V12_SHARE_GROWTH
#define V12_SHARE_GROWTH .02
#endif
typedef struct {int count;double A[640],b[128],H[25],g[5],initial[5];} MPCProblem;
static void mpc_add(MPCProblem*q,const double*row,double bound){
 double norm=sqrt(q5_dot(row,row,5));if(norm<1e-15){if(bound< -1e-10)mexErrMsgIdAndTxt("v12:InfeasibleConstant","Unexpected infeasible nominal constraint");return;}
 if(q->count>=128)mexErrMsgIdAndTxt("v12:Rows","QPconstraint capacity exceeded");int n=q->count++;
 for(int i=0;i<5;i++)q->A[5*n+i]=row[i]/norm;q->b[n]=bound/norm;
}
static void mpc_build(MPCProblem*q,const double*p,const double*model,const double*x,double M,const double*ref,const double*oldU,const double*rho,const double*lo,const double*hi,const double*cap,double loTotal,double hiTotal,double credit,double baseTotal,double maxCredit){
 memset(q,0,sizeof(*q));double scale=p[PG_SCALE],row[5],peak=0;
 for(int i=0;i<5;i++){q->H[5*i+i]=i<3?.01:(i==3?.002:1e-6);q->g[i]=i<3?-.01*oldU[i]/scale:(i==4?1:0);q->initial[i]=i<3?oldU[i]/scale:0;}
 for(int i=0;i<3;i++){
  memset(row,0,40);row[i]=1;mpc_add(q,row,hi[i]/scale);row[i]=-1;mpc_add(q,row,-lo[i]/scale);
  memset(row,0,40);row[i]=1;row[3]=rho[i];mpc_add(q,row,cap[i]/scale);row[i]=-1;row[3]=-rho[i];mpc_add(q,row,cap[i]/scale);
  memset(row,0,40);row[3]=rho[i];mpc_add(q,row,p[PG_SLEW+i]*.005/scale);row[3]=-rho[i];mpc_add(q,row,p[PG_SLEW+i]*.005/scale);
 }
 row[0]=row[1]=row[2]=1;row[3]=row[4]=0;mpc_add(q,row,hiTotal/scale);row[0]=row[1]=row[2]=-1;mpc_add(q,row,-loTotal/scale);
 memset(row,0,40);row[4]=-1;mpc_add(q,row,0);
 for(int h=0;h<5;h++){
  double at[3],bt[3][3],dd[3],sumAt=0,sumBt[3]={0},sumD=0,baseTorque[3],sumBase=0;
  for(int i=0;i<3;i++){
   int r=3*h+i;at[i]=model[330+r]*M;for(int k=0;k<11;k++)at[i]+=model[r+15*k]*x[k];dd[i]=0;
   for(int k=0;k<3;k++){bt[i][k]=model[360+9*h+i+3*k];sumBt[k]+=bt[i][k];dd[i]+=MPC_DELAY_TAU[h][i][k]*rho[k];}
   sumAt+=at[i];sumD+=dd[i];baseTorque[i]=at[i]+q5_dot(bt[i],oldU,3);sumBase+=baseTorque[i];peak=fmax(peak,fabs(baseTorque[i]));
   for(int sign=-1;sign<=1;sign+=2){for(int k=0;k<3;k++)row[k]=sign*bt[i][k];row[3]=sign*dd[i];row[4]=-1;mpc_add(q,row,-sign*at[i]/scale);}
  }
  for(int i=0;i<3;i++){
   double freeShare=(at[i]-rho[i]*sumAt)/scale,bound=fmax(1,(1+V12_SHARE_GROWTH)*fabs(baseTorque[i]-rho[i]*sumBase))/scale;
   for(int sign=-1;sign<=1;sign+=2){for(int k=0;k<3;k++)row[k]=sign*(bt[i][k]-rho[i]*sumBt[k]);row[3]=sign*(dd[i]-rho[i]*sumD);row[4]=0;mpc_add(q,row,bound-sign*freeShare);}
  }
  for(int which=0;which<2;which++){
   const double*F=which?MPC_FREE_SPEED[h]:MPC_FREE_BETA[h];const double*B=which?MPC_INPUT_SPEED[h]:MPC_INPUT_BETA[h];const double*D=which?MPC_DELAY_SPEED[h]:MPC_DELAY_BETA[h];
   double a=(which?MPC_LOAD_SPEED[h]:MPC_LOAD_BETA[h])*M,target=which?ref[1]:ref[0]+MPC_HORIZONS[h]*ref[1],d=0;
   for(int k=0;k<11;k++)a+=F[k]*x[k];for(int k=0;k<3;k++)d+=D[k]*rho[k];
   double baseline=a+q5_dot(B,oldU,3)-target,guard=(which?V12_SPEED_GUARD:.001)*3.14159265358979323846/180,limit=fabs(baseline)+guard;
   for(int sign=-1;sign<=1;sign+=2){for(int k=0;k<3;k++)row[k]=sign*B[k]*scale;row[3]=sign*d*scale;row[4]=0;mpc_add(q,row,limit-sign*(a-target));}
  }
 }
 double heldCredit=credit+.03*(g1_sum3(oldU)-baseTotal),lower=fmin(0,heldCredit),upper=fmax(maxCredit,heldCredit),freeCredit=credit-.03*baseTotal;
 row[0]=row[1]=row[2]=.03*scale;row[3]=.025*scale;row[4]=0;mpc_add(q,row,upper-freeCredit);for(int i=0;i<4;i++)row[i]=-row[i];mpc_add(q,row,-lower+freeCredit);
 memset(row,0,40);row[3]=1;mpc_add(q,row,0);row[3]=-1;mpc_add(q,row,0);
 q->initial[4]=peak/scale+1e-9;
}
#endif
