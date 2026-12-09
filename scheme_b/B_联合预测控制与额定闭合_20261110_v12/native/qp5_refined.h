#ifndef V12_QP5_H
#define V12_QP5_H
#include <math.h>
#include <string.h>
#define Q5_N 5
#define Q5_M 128
static double q5_dot(const double*a,const double*b,int n){double s=0;for(int i=0;i<n;i++)s+=a[i]*b[i];return s;}
static int q5_linear(double*A,double*b,int n,double*x){
 for(int k=0;k<n;k++){
  int pivot=k;for(int i=k+1;i<n;i++)if(fabs(A[i*n+k])>fabs(A[pivot*n+k]))pivot=i;
  if(fabs(A[pivot*n+k])<1e-15)return 0;
  if(pivot!=k){for(int j=k;j<n;j++){double t=A[k*n+j];A[k*n+j]=A[pivot*n+j];A[pivot*n+j]=t;}double t=b[k];b[k]=b[pivot];b[pivot]=t;}
  for(int i=k+1;i<n;i++){double f=A[i*n+k]/A[k*n+k];for(int j=k+1;j<n;j++)A[i*n+j]-=f*A[k*n+j];b[i]-=f*b[k];}
 }
 for(int i=n-1;i>=0;i--){double s=b[i];for(int j=i+1;j<n;j++)s-=A[i*n+j]*x[j];x[i]=s/A[i*n+i];}return 1;
}
static int q5_basis(const double*A,const int*active,int m,double*Q,double*R){
 memset(Q,0,25*sizeof(double));memset(R,0,25*sizeof(double));
 for(int j=0;j<m;j++){
  double v[5];memcpy(v,A+5*active[j],40);
  for(int pass=0;pass<2;pass++)for(int k=0;k<j;k++){double r=q5_dot(v,Q+5*k,5);R[5*j+k]+=r;for(int i=0;i<5;i++)v[i]-=r*Q[5*k+i];}
  double length=sqrt(q5_dot(v,v,5));if(length<1e-9)return 0;R[5*j+j]=length;for(int i=0;i<5;i++)Q[5*j+i]=v[i]/length;
 }return 1;
}
static int q5_independent(const double*row,const double*Q,int m){
 double v[5];memcpy(v,row,40);for(int pass=0;pass<2;pass++)for(int k=0;k<m;k++){double f=q5_dot(v,Q+5*k,5);for(int i=0;i<5;i++)v[i]-=f*Q[5*k+i];}return sqrt(q5_dot(v,v,5))>1e-9;
}
/* Feasible primal active-set QP. H row-majorSPD; all constraints A*x<=b.
   Rows must have unit norm. The current original action is the feasible anchor. */
static int q5_solve(const double*H,const double*g,const double*A,const double*b,int nc,const double*initial,double*x,double*dual,int*iterations,int*nactive,double*primal,double*stationarity){
 int active[5],m=0;double Q[25],R[25];if(nc<1||nc>128)return 0;memcpy(x,initial,40);memset(dual,0,nc*sizeof(double));
 for(int i=0;i<nc;i++)if(q5_dot(A+5*i,x,5)>b[i]+2e-10)return -1;
 for(int it=0;it<200;it++){
  if(!q5_basis(A,active,m,Q,R))return -2;
  /* Correct accumulated floating-point drift on active equalities before
     calculating the next tangent step. No feasibility tolerance is relaxed. */
  for(int refine=0;refine<2&&m;refine++){
   double correction[5]={0};
   for(int j=0;j<m;j++){
    double residual=b[active[j]]-q5_dot(A+5*active[j],x,5);
    for(int k=0;k<j;k++)residual-=R[5*j+k]*correction[k];
    correction[j]=residual/R[5*j+j];
   }
   for(int i=0;i<5;i++)for(int j=0;j<m;j++)x[i]+=Q[5*j+i]*correction[j];
  }
  for(int i=0;i<nc;i++)if(q5_dot(A+5*i,x,5)>b[i]+2e-10)return -9;

  double grad[5],Z[25]={0};int nz=0;
  for(int i=0;i<5;i++){grad[i]=g[i];for(int j=0;j<5;j++)grad[i]+=H[5*i+j]*x[j];}
  for(int axis=0;axis<5&&nz<5-m;axis++){
   double v[5]={0};v[axis]=1;
   for(int pass=0;pass<2;pass++){
    for(int k=0;k<m;k++){double f=q5_dot(v,Q+5*k,5);for(int i=0;i<5;i++)v[i]-=f*Q[5*k+i];}
    for(int k=0;k<nz;k++){double f=q5_dot(v,Z+5*k,5);for(int i=0;i<5;i++)v[i]-=f*Z[5*k+i];}
   }
   double length=sqrt(q5_dot(v,v,5));if(length>1e-9){for(int i=0;i<5;i++)Z[5*nz+i]=v[i]/length;nz++;}
  }
  if(nz!=5-m)return -3;
  double direction[5]={0};
  if(nz){
   double reduced[25]={0},rhs[5]={0},d[5]={0};
   for(int i=0;i<nz;i++){
    rhs[i]=-q5_dot(Z+5*i,grad,5);
    for(int j=0;j<nz;j++)for(int k=0;k<5;k++)for(int l=0;l<5;l++)reduced[nz*i+j]+=Z[5*i+k]*H[5*k+l]*Z[5*j+l];
   }
   if(!q5_linear(reduced,rhs,nz,d))return -4;
   for(int i=0;i<5;i++)for(int j=0;j<nz;j++)direction[i]+=Z[5*j+i]*d[j];
  }
  double norm=0;for(int i=0;i<5;i++)norm=fmax(norm,fabs(direction[i]));
  if(norm<1e-10){
   double lambda[5]={0};
   for(int i=m-1;i>=0;i--){double v=-q5_dot(Q+5*i,grad,5);for(int j=i+1;j<m;j++)v-=R[5*j+i]*lambda[j];lambda[i]=v/R[5*i+i];}
   int remove=-1;for(int j=0;j<m;j++)if(lambda[j]<-1e-8&&(remove<0||active[j]<active[remove]))remove=j;
   if(remove>=0){for(int j=remove;j<m-1;j++)active[j]=active[j+1];m--;continue;}
   memset(dual,0,nc*sizeof(double));for(int j=0;j<m;j++)dual[active[j]]=fmax(0,lambda[j]);
   *primal=0;*stationarity=0;
   for(int i=0;i<nc;i++)*primal=fmax(*primal,q5_dot(A+5*i,x,5)-b[i]);
   for(int j=0;j<5;j++){double r=grad[j];for(int i=0;i<nc;i++)r+=A[5*i+j]*dual[i];*stationarity=fmax(*stationarity,fabs(r));}
   *iterations=it+1;*nactive=m;
   return *primal<=2e-10&&*stationarity<=1e-7?1:-5;
  }
  double alpha=1;int blocker=-1;
  for(int i=0;i<nc;i++){
   int included=0;for(int j=0;j<m;j++)if(active[j]==i)included=1;if(included)continue;
   double d=q5_dot(A+5*i,direction,5);if(d<=1e-12)continue;
   if(!q5_independent(A+5*i,Q,m)){if(d<1e-8)continue;return -6;}
   double step=fmax(0,(b[i]-q5_dot(A+5*i,x,5))/d);
   if(step<alpha-1e-12||(fabs(step-alpha)<=1e-12&&(blocker<0||i<blocker))){alpha=step;blocker=i;}
  }
  for(int i=0;i<5;i++)x[i]+=alpha*direction[i];
  if(blocker>=0&&alpha<1-1e-12){if(m>=5)return -7;active[m++]=blocker;}
 }
 return -8;
}
#endif
