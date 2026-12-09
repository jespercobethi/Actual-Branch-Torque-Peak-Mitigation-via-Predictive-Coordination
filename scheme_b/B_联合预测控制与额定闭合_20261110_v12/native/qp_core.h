#ifndef G1_QP_CORE_H
#define G1_QP_CORE_H
#include <math.h>
static double g1_clip(double v,double lo,double hi){return v<lo?lo:(v>hi?hi:v);}
static double g1_sum3(const double*x){return x[0]+x[1]+x[2];}
static double g1_qobj(const double*H,const double*g,const double*x){
 double v=0;int i,j;for(i=0;i<3;i++){v+=g[i]*x[i];for(j=0;j<3;j++)v+=.5*x[i]*H[i+3*j]*x[j];}return v;
}
static int g1_qfeasible(const double*x,const double*lo,const double*hi,double T){
 int i;for(i=0;i<3;i++)if(x[i]<lo[i]-1e-10||x[i]>hi[i]+1e-10)return 0;
 return fabs(g1_sum3(x)-T)<1e-9;
}
static int g1_qp3(const double*H,const double*g,const double*lo,const double*hi,double T,double*out){
 double aa=H[0]-H[6]-H[2]+H[8],bb=H[3]-H[6]-H[5]+H[8],cc=H[4]-H[7]-H[5]+H[8];
 double det=aa*cc-bb*bb,gg0,gg1,x[3],best=INFINITY;int i,j,k,s,found=0;
 if(aa<=0||cc<=0||det<=0)return 0;
 if(fabs(T-g1_sum3(hi))<1e-12){for(i=0;i<3;i++)out[i]=hi[i];return 1;}
 if(fabs(T-g1_sum3(lo))<1e-12){for(i=0;i<3;i++)out[i]=lo[i];return 1;}
 gg0=g[0]-g[2]+(H[6]-H[8])*T;gg1=g[1]-g[2]+(H[7]-H[8])*T;
 x[0]=(-cc*gg0+bb*gg1)/det;x[1]=(bb*gg0-aa*gg1)/det;x[2]=T-x[0]-x[1];
 if(g1_qfeasible(x,lo,hi,T)){best=g1_qobj(H,g,x);for(i=0;i<3;i++)out[i]=x[i];found=1;}
 for(i=0;i<3;i++)for(s=0;s<2;s++){
  double R,L,U,h,n,val;j=(i+1)%3;k=(i+2)%3;x[i]=s?hi[i]:lo[i];R=T-x[i];
  L=fmax(lo[j],R-hi[k]);U=fmin(hi[j],R-lo[k]);if(L>U+1e-12)continue;
  h=H[j+3*j]-2*H[j+3*k]+H[k+3*k];if(h<=0)return 0;
  n=(H[j+3*i]-H[k+3*i])*x[i]+(H[j+3*k]-H[k+3*k])*R+g[j]-g[k];
  x[j]=g1_clip(-n/h,L,U);x[k]=R-x[j];if(!g1_qfeasible(x,lo,hi,T))continue;
  val=g1_qobj(H,g,x);if(!found||val<best){best=val;for(k=0;k<3;k++)out[k]=x[k];found=1;}
 }
 return found;
}
#endif
