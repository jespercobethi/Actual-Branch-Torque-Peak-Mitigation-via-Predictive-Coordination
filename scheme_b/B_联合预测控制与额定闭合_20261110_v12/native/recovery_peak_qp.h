#ifndef B_RECOVERY_PEAK_QP_H
#define B_RECOVERY_PEAK_QP_H
#include "qp5_feasible.h"
#include <stdio.h>
#include <stdlib.h>
static int br_add(double*A,double*b,int*n,const double*r,double bound){
 double length=sqrt(q5_dot(r,r,5));if(length<1e-15)return bound>=-2e-10;
 if(*n>=128)return 0;for(int k=0;k<5;k++)A[5*(*n)+k]=r[k]/length;b[*n]=bound/length;(*n)++;return 1;
}
static int br_solve(const double*old,const double*lo,const double*hi,const double*at,const double*model,const double*rho,double upper,double maximum,double scale,double*answer,int*iterations,double*primal,double*stationarity){
 double H[25]={0},g[5]={0},A[640],b[128],initial[5]={0},x[5],dual[128];int nc=0,active=0;
 for(int i=0;i<5;i++)H[5*i+i]=i<3?.01:1.;
 for(int i=0;i<3;i++){
  initial[i]=old[i]/scale;g[i]=-1-.01*initial[i];double r[5]={0};r[i]=1;if(!br_add(A,b,&nc,r,hi[i]/scale))return -10;r[i]=-1;if(!br_add(A,b,&nc,r,-lo[i]/scale))return -10;
 }
 double sum[5]={1,1,1,0,0};if(!br_add(A,b,&nc,sum,upper/scale))return -10;for(int i=0;i<3;i++)sum[i]=-1;if(!br_add(A,b,&nc,sum,-(old[0]+old[1]+old[2])/scale))return -10;
 for(int i=3;i<5;i++){double r[5]={0};r[i]=1;if(!br_add(A,b,&nc,r,0))return -10;r[i]=-1;if(!br_add(A,b,&nc,r,0))return -10;}
 for(int j=0;j<5;j++){
  double baseline[3],freeTotal=at[3*j]+at[3*j+1]+at[3*j+2],baseTotal=0,Btotal[3]={0};
  for(int i=0;i<3;i++){baseline[i]=at[3*j+i];for(int k=0;k<3;k++){double B=model[360+9*j+i+3*k];baseline[i]+=B*old[k];Btotal[k]+=B;}baseTotal+=baseline[i];}
  for(int i=0;i<3;i++){
   double r[5]={0};for(int k=0;k<3;k++)r[k]=model[360+9*j+i+3*k];
   if(!br_add(A,b,&nc,r,(maximum-at[3*j+i])/scale))return -10;for(int k=0;k<3;k++)r[k]=-r[k];if(!br_add(A,b,&nc,r,(maximum+at[3*j+i])/scale))return -10;
   double bound=fmax(1.,1.05*fabs(baseline[i]-rho[i]*baseTotal))/scale;double free=(at[3*j+i]-rho[i]*freeTotal)/scale;
   for(int k=0;k<3;k++)r[k]=model[360+9*j+i+3*k]-rho[i]*Btotal[k];if(!br_add(A,b,&nc,r,bound-free))return -10;for(int k=0;k<3;k++)r[k]=-r[k];if(!br_add(A,b,&nc,r,bound+free))return -10;
  }
 }
 int code=q5_solve(H,g,A,b,nc,initial,x,dual,iterations,&active,primal,stationarity);
 if(code!=1){const char*path=getenv("B12_FAILED_QP_PATH");if(path&&path[0]){FILE*f=fopen(path,"wb");if(f){unsigned int count=(unsigned int)nc;fwrite("Q5FAIL01",1,8,f);fwrite(&count,4,1,f);fwrite(H,8,25,f);fwrite(g,8,5,f);fwrite(A,8,5*nc,f);fwrite(b,8,nc,f);fwrite(initial,8,5,f);fclose(f);}}return code;}
 for(int i=0;i<3;i++)answer[i]=x[i]*scale;return 1;
}
#endif
