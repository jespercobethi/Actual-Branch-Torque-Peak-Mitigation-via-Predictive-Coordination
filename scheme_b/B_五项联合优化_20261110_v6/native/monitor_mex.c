#include "mex.h"
#include <math.h>
#include "handoff_layout.h"
__declspec(dllexport) void mexFunction(int nlhs,mxArray*plhs[],int nrhs,const mxArray*prhs[]){
 const double *y,*tau,*M,*U,*p,*model,*old;double *pred,*state,*delta,eta,x[11],dx[3];int i,j,k;
 if(nrhs!=8||nlhs!=3)mexErrMsgIdAndTxt("b4monitor:Arguments","frame,tauhat,Mhat,U,parameters,model,LPFstate,weight -> forecast,state,correction");
 for(i=0;i<8;i++)if(!mxIsDouble(prhs[i])||mxIsComplex(prhs[i])||mxIsSparse(prhs[i]))mexErrMsgIdAndTxt("b4monitor:Type","Real dense doubles required");
 if(mxGetNumberOfElements(prhs[0])!=14||mxGetNumberOfElements(prhs[1])!=3||mxGetNumberOfElements(prhs[2])!=1||mxGetNumberOfElements(prhs[3])!=3||mxGetNumberOfElements(prhs[4])!=PG_COUNT||mxGetNumberOfElements(prhs[5])!=450||mxGetNumberOfElements(prhs[7])!=1||(mxGetNumberOfElements(prhs[6])!=0&&mxGetNumberOfElements(prhs[6])!=3))mexErrMsgIdAndTxt("b4monitor:Size","Frozen three-motor five-node interface required");
 y=mxGetPr(prhs[0]);tau=mxGetPr(prhs[1]);M=mxGetPr(prhs[2]);U=mxGetPr(prhs[3]);p=mxGetPr(prhs[4]);model=mxGetPr(prhs[5]);old=mxGetPr(prhs[6]);eta=mxGetScalar(prhs[7]);
 for(i=0;i<8;i++)for(j=0;j<(int)mxGetNumberOfElements(prhs[i]);j++)if(!mxIsFinite(mxGetPr(prhs[i])[j]))mexErrMsgIdAndTxt("b4monitor:Finite","Nonfinite monitor input");
 if(eta<0||eta>1)mexErrMsgIdAndTxt("b4monitor:Weight","Weight must be in[0,1]");
 plhs[0]=mxCreateDoubleMatrix(3,5,mxREAL);plhs[1]=mxCreateDoubleMatrix(3,1,mxREAL);plhs[2]=mxCreateDoubleMatrix(3,5,mxREAL);
 pred=mxGetPr(plhs[0]);state=mxGetPr(plhs[1]);delta=mxGetPr(plhs[2]);x[3]=y[12];x[7]=y[13];
 for(i=0;i<3;i++){
  double rel=y[4*i+1]/p[PG_N+i]-y[13];double elastic=p[PG_K+i]*(y[4*i]/p[PG_N+i]-y[12])+p[PG_C+i]*rel;
  state[i]=mxGetNumberOfElements(prhs[6])?p[PG_ALPHA_OBS]*old[i]+(1-p[PG_ALPHA_OBS])*elastic:elastic;
  dx[i]=eta*(elastic-state[i])/p[PG_K+i];x[i]=y[12]+(tau[i]-p[PG_C+i]*rel)/p[PG_K+i]+dx[i];x[4+i]=y[4*i+1]/p[PG_N+i];
  x[8+i]=p[PG_N+i]*1.5*p[PG_POLES]*(p[PG_PSI+i]*y[4*i+3]+(p[PG_LD+i]-p[PG_LQ+i])*y[4*i+2]*y[4*i+3]);
 }
 for(j=0;j<5;j++)for(i=0;i<3;i++){
  int row=3*j+i;double value=model[330+row]*M[0],change=0;
  for(k=0;k<11;k++)value+=model[row+15*k]*x[k];
  for(k=0;k<3;k++){value+=model[360+9*j+i+3*k]*U[k];change+=model[row+15*k]*dx[k];}
  pred[row]=value;delta[row]=change;
 }
}
