#include "g4_dissipative_fast_v1.cpp"
/* Independent equation copy of the old 31-double linear plant.
   Only for replaying the SAME voltage/load/friction, never motor selection. */
struct LinearTrueP {double Rs[3],Ld[3],Lq[3],psi[3],J[3],b[3],N[3],k[3],c[3],pole,Jb,bb,bus;};
static void linear_old_rhs(const double*x,const double*u,const LinearTrueP*p,const double*b,double M,double*dx){
 double sTau=0;for(int j=0;j<3;j++){
  double theta=x[4*j],w=x[4*j+1],id=x[4*j+2],iq=x[4*j+3],we=p->pole*w;
  double delta=theta/p->N[j]-x[12],dv=w/p->N[j]-x[13],tau=p->k[j]*delta+p->c[j]*dv;
  double Te=1.5*p->pole*(p->psi[j]*iq+(p->Ld[j]-p->Lq[j])*id*iq);
  dx[4*j]=w;dx[4*j+1]=(Te-tau/p->N[j]-b[j]*w)/p->J[j];
  dx[4*j+2]=(u[2*j]-p->Rs[j]*id+we*p->Lq[j]*iq)/p->Ld[j];
  dx[4*j+3]=(u[2*j+1]-p->Rs[j]*iq-we*(p->Ld[j]*id+p->psi[j]))/p->Lq[j];sTau+=tau;
 }dx[12]=x[13];dx[13]=(sTau-M-p->bb*x[13])/p->Jb;
}
extern "C" G4_API int g4_linear_replay(const double*parameters,const double*x0,const double*u,const double*load,const double*friction,double dt,int32_t sub,int32_t n,double*out){
 if(!parameters||!x0||!u||!load||!friction||!out||n<2||sub<1||sub>16)return error("INVALID_LINEAR_REPLAY_INPUT");
 LinearTrueP p;memcpy(&p,parameters,31*sizeof(double));double x[14],k1[14],k2[14],k3[14],k4[14],tmp[14],h=dt/sub;memcpy(x,x0,sizeof(x));
 for(int step=0;step<n;step++){
  memcpy(out+14*step,x,sizeof(x));if(step==n-1)break;
  const double*voltage=u+6*step;const double*b=friction+3*step;
  for(int s=0;s<sub;s++){
   linear_old_rhs(x,voltage,&p,b,load[step],k1);for(int j=0;j<14;j++)tmp[j]=x[j]+h*k1[j]/2;
   linear_old_rhs(tmp,voltage,&p,b,load[step],k2);for(int j=0;j<14;j++)tmp[j]=x[j]+h*k2[j]/2;
   linear_old_rhs(tmp,voltage,&p,b,load[step],k3);for(int j=0;j<14;j++)tmp[j]=x[j]+h*k3[j];
   linear_old_rhs(tmp,voltage,&p,b,load[step],k4);for(int j=0;j<14;j++)x[j]=x[j]+(h/6)*(((k1[j]+2*k2[j])+2*k3[j])+k4[j]);
   if(!finite_array(x,14))return error("NONFINITE_OLD_LINEAR_REPLAY");
  }
 }return 0;
}
