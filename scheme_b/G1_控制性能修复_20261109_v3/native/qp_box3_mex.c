#include "mex.h"
#include <math.h>

static double clip(double x,double a,double b){return x<a?a:(x>b?b:x);}
static double objective(const double *H,const double *g,const double *x){
    double v=0;int i,j;
    for(i=0;i<3;i++){v+=g[i]*x[i];for(j=0;j<3;j++)v+=0.5*x[i]*H[i+3*j]*x[j];}
    return v;
}
static int feasible(const double*x,const double*lo,const double*hi,double total){
    int i;double s=0;for(i=0;i<3;i++){if(x[i]<lo[i]-1e-10||x[i]>hi[i]+1e-10)return 0;s+=x[i];}
    return fabs(s-total)<1e-9;
}
__declspec(dllexport) void mexFunction(int nlhs,mxArray *plhs[],int nrhs,const mxArray *prhs[]){
    const double *H,*g,*lo,*hi;double total,*out,best=mxGetInf(),x[3],chosen[3];
    double aa,bb,cc,gg0,gg1,det,tol=1e-12;int i,j,k,side,found=0;
    if(nrhs!=5||nlhs<1||nlhs>2)mexErrMsgIdAndTxt("g1:qpArguments","H,g,lo,hi,total required; one or two outputs.");
    for(i=0;i<5;i++)if(!mxIsDouble(prhs[i])||mxIsComplex(prhs[i])||mxIsSparse(prhs[i]))mexErrMsgIdAndTxt("g1:qpType","Dense real double arrays required.");
    if(mxGetNumberOfElements(prhs[0])!=9||mxGetNumberOfElements(prhs[1])!=3||mxGetNumberOfElements(prhs[2])!=3||mxGetNumberOfElements(prhs[3])!=3||mxGetNumberOfElements(prhs[4])!=1)mexErrMsgIdAndTxt("g1:qpSize","Three-variable QP only.");
    H=mxGetPr(prhs[0]);g=mxGetPr(prhs[1]);lo=mxGetPr(prhs[2]);hi=mxGetPr(prhs[3]);total=mxGetScalar(prhs[4]);
    for(i=0;i<9;i++)if(!mxIsFinite(H[i]))mexErrMsgIdAndTxt("g1:qpFinite","Nonfinite H.");
    for(i=0;i<3;i++)for(j=i+1;j<3;j++)if(fabs(H[i+3*j]-H[j+3*i])>1e-10)mexErrMsgIdAndTxt("g1:qpSymmetry","Symmetric H required.");
    for(i=0;i<3;i++)if(!mxIsFinite(g[i])||!mxIsFinite(lo[i])||!mxIsFinite(hi[i])||lo[i]>hi[i])mexErrMsgIdAndTxt("g1:qpBounds","Invalid QP bounds.");
    if(!mxIsFinite(total)||total<lo[0]+lo[1]+lo[2]-tol||total>hi[0]+hi[1]+hi[2]+tol)mexErrMsgIdAndTxt("g1:qpInfeasible","Infeasible equality total.");
    aa=H[0]-H[6]-H[2]+H[8];bb=H[3]-H[6]-H[5]+H[8];cc=H[4]-H[7]-H[5]+H[8];
    det=aa*cc-bb*bb;
    if(aa<=0||cc<=0||det<=0)mexErrMsgIdAndTxt("g1:qpConvexity","Reduced Hessian is not positive definite.");
    if(fabs(total-(hi[0]+hi[1]+hi[2]))<tol){for(i=0;i<3;i++)chosen[i]=hi[i];found=1;}
    else if(fabs(total-(lo[0]+lo[1]+lo[2]))<tol){for(i=0;i<3;i++)chosen[i]=lo[i];found=1;}
    else{
        gg0=g[0]-g[2]+(H[6]-H[8])*total;gg1=g[1]-g[2]+(H[7]-H[8])*total;
        x[0]=(-cc*gg0+bb*gg1)/det;x[1]=(bb*gg0-aa*gg1)/det;x[2]=total-x[0]-x[1];
        if(feasible(x,lo,hi,total)){best=objective(H,g,x);for(i=0;i<3;i++)chosen[i]=x[i];found=1;}
        for(i=0;i<3;i++)for(side=0;side<2;side++){
            double R,L,U,h,n,val;
            j=(i+1)%3;k=(i+2)%3;x[i]=side?hi[i]:lo[i];R=total-x[i];
            L=fmax(lo[j],R-hi[k]);U=fmin(hi[j],R-lo[k]);if(L>U+tol)continue;
            h=H[j+3*j]-2*H[j+3*k]+H[k+3*k];
            n=(H[j+3*i]-H[k+3*i])*x[i]+(H[j+3*k]-H[k+3*k])*R+g[j]-g[k];
            if(h<=0)mexErrMsgIdAndTxt("g1:qpConvexity","Nonpositive edge Hessian.");
            x[j]=clip(-n/h,L,U);x[k]=R-x[j];if(!feasible(x,lo,hi,total))continue;
            val=objective(H,g,x);if(!found||val<best){best=val;for(k=0;k<3;k++)chosen[k]=x[k];found=1;}
        }
    }
    if(!found)mexErrMsgIdAndTxt("g1:qpNoSolution","No feasible optimum found.");
    plhs[0]=mxCreateDoubleMatrix(3,1,mxREAL);out=mxGetPr(plhs[0]);for(i=0;i<3;i++)out[i]=chosen[i];
    if(nlhs==2)plhs[1]=mxCreateDoubleScalar(objective(H,g,chosen));
}
