#include "mex.h"
#include <math.h>
#include <float.h>
#include "handoff_layout.h"
__declspec(dllexport) void mexFunction(int nlhs,mxArray*plhs[],int nrhs,const mxArray*prhs[]){
 const double*y,*iq,*p,*xi;double dt,*u,*next,*raw,*sat;int i,frame;
 if(nrhs!=5||nlhs!=4)mexErrMsgIdAndTxt("g1native:PIArguments","omega/id/iq, reference, frozen parameters, integral, dt -> u,integral,raw,saturation.");
 for(i=0;i<5;i++)if(!mxIsDouble(prhs[i])||mxIsSparse(prhs[i])||mxIsComplex(prhs[i]))mexErrMsgIdAndTxt("g1native:PIType","Dense real double inputs required.");
 frame=mxGetNumberOfElements(prhs[0])==14;
 if((mxGetNumberOfElements(prhs[0])!=9&&!frame)||mxGetNumberOfElements(prhs[1])!=3||mxGetNumberOfElements(prhs[2])!=PG_COUNT||mxGetNumberOfElements(prhs[3])!=6||mxGetNumberOfElements(prhs[4])!=1)mexErrMsgIdAndTxt("g1native:PISize","Current-loop dimensions invalid.");
 y=mxGetPr(prhs[0]);iq=mxGetPr(prhs[1]);p=mxGetPr(prhs[2]);xi=mxGetPr(prhs[3]);dt=mxGetScalar(prhs[4]);
 if(!mxIsFinite(dt)||dt<=0||p[PG_UDC]<=0)mexErrMsgIdAndTxt("g1native:PIParameter","Invalid current-loop time or bus voltage.");
 for(i=0;i<PG_COUNT;i++)if(!mxIsFinite(p[i]))mexErrMsgIdAndTxt("g1native:PIParameter","Nonfinite frozen parameter.");
 for(i=0;i<(frame?14:9);i++)if(!mxIsFinite(y[i]))mexErrMsgIdAndTxt("g1native:PIInput","Nonfinite measurement.");
 for(i=0;i<3;i++)if(!mxIsFinite(iq[i])||!mxIsFinite(xi[2*i])||!mxIsFinite(xi[2*i+1]))mexErrMsgIdAndTxt("g1native:PIInput","Nonfinite reference/integral.");
 plhs[0]=mxCreateDoubleMatrix(2,3,mxREAL);plhs[1]=mxCreateDoubleMatrix(2,3,mxREAL);plhs[2]=mxCreateDoubleMatrix(2,3,mxREAL);plhs[3]=mxCreateDoubleMatrix(1,3,mxREAL);
 u=mxGetPr(plhs[0]);next=mxGetPr(plhs[1]);raw=mxGetPr(plhs[2]);sat=mxGetPr(plhs[3]);
 for(i=0;i<3;i++){
  double omega=frame?y[4*i+1]:y[i],id=frame?y[4*i+2]:y[3+i],actual_iq=frame?y[4*i+3]:y[6+i];
  double ed=-id,eq=iq[i]-actual_iq,wd=p[PG_POLES]*omega,nd=xi[2*i]+(dt*p[PG_KI_I+i])*ed,nq=xi[2*i+1]+(dt*p[PG_KI_I+i])*eq;
  double rd=(p[PG_KP_I+i]*ed+nd)-wd*p[PG_LQ+i]*actual_iq;
  double rq=(p[PG_KP_I+i]*eq+nq)+wd*(p[PG_LD+i]*id+p[PG_PSI+i]);
  double norm=sqrt(rd*rd+rq*rq),factor=fmin(1,(p[PG_UDC]/sqrt(3))/fmax(norm,DBL_EPSILON));
  if(!mxIsFinite(rd)||!mxIsFinite(rq))mexErrMsgIdAndTxt("g1native:PINonfinite","Nonfinite PI state/input.");
  raw[2*i]=rd;raw[2*i+1]=rq;u[2*i]=rd*factor;u[2*i+1]=rq*factor;
  next[2*i]=nd+(dt*p[PG_KAW_I])*(u[2*i]-rd);next[2*i+1]=nq+(dt*p[PG_KAW_I])*(u[2*i+1]-rq);sat[i]=factor<1-1e-12;
 }
}
