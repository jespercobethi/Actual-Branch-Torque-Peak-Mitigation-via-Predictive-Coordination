#include "g4_regression_fast_v1.cpp"
#include <windows.h>
struct NominalPort {Map m[3];double p[16],xi[6],stats[4];};
static double g4_seconds(){LARGE_INTEGER c,f;QueryPerformanceCounter(&c);QueryPerformanceFrequency(&f);return (double)c.QuadPart/(double)f.QuadPart;}
static int nominal_torque(const Map*m,double id,double iq,double theta,double T,double w,double*out){
 double x[5]={id,iq,m->p[14]*theta,T,w},f[12];if(field(m,x,f))return 1;
 *out=1.5*m->p[14]*(f[1]*iq-f[2]*id+f[6]);return 0;
}
extern "C" G4_API void*g4_nominal_port_create(const void*a,const void*b,const void*c,const double*p){
 if(!a||!b||!c||!finite_array(p,16)){error("INVALID_NOMINAL_PORT");return NULL;}
 NominalPort*q=(NominalPort*)calloc(1,sizeof(NominalPort));if(!q){error("ALLOCATION_FAILURE");return NULL;}
 q->m[0]=*(const Map*)a;q->m[1]=*(const Map*)b;q->m[2]=*(const Map*)c;memcpy(q->p,p,16*sizeof(double));
 for(int j=0;j<3;j++)if(p[2+j]<=0||p[5+j]<=0||p[8+j]<=0||p[12+j]<=0){free(q);error("INVALID_NOMINAL_GEAR_OR_PI_GAINS");return NULL;}
 if(p[15]!=0&&p[15]!=1){free(q);error("UNKNOWN_NOMINAL_PI_RULE");return NULL;}
 return q;
}
extern "C" G4_API void g4_nominal_port_destroy(void*p){free(p);}
extern "C" G4_API int g4_nominal_port_reset(void*p){if(!p)return error("NULL_NOMINAL_PORT");memset(((NominalPort*)p)->xi,0,6*sizeof(double));memset(((NominalPort*)p)->stats,0,4*sizeof(double));return 0;}
extern "C" G4_API int g4_nominal_port_stats(const void*p,double*out){if(!p||!out)return error("NULL_NOMINAL_PORT");memcpy(out,((const NominalPort*)p)->stats,4*sizeof(double));return 0;}
static int current_resource(const Map*m,double received){
 if(!isfinite(received)||received<0)return error("INVALID_RECEIVED_CAPACITY");
 if(-received<m->p[6]||received>m->p[7]||received>m->p[12])return error("NOMINAL_MAP_MUST_COVER_FULL_RECEIVED_CURRENT_RESOURCE");return 0;
}
extern "C" G4_API int g4_nominal_prepare(void*vp,const double*raw,const double*received,double*torque,double*cap){
 double start=g4_seconds();NominalPort*p=(NominalPort*)vp;if(!p||!finite_array(raw,14)||!finite_array(received,3))return error("INVALID_NOMINAL_PUBLIC_INPUT");
 for(int j=0;j<3;j++){
  const Map*m=p->m+j;double measured,positive,negative;const double*x=raw+4*j;
  if(current_resource(m,received[j])||nominal_torque(m,x[2],x[3],x[0],p->p[0],x[1],&measured)||
     nominal_torque(m,0,received[j],x[0],p->p[0],x[1],&positive)||nominal_torque(m,0,-received[j],x[0],p->p[0],x[1],&negative))return 1;
  torque[j]=p->p[2+j]*measured;cap[j]=p->p[2+j]*fmax(0,fmin(positive,-negative));
 }p->stats[0]+=g4_seconds()-start;return 0;
}
extern "C" G4_API int g4_nominal_inverse3(void*vp,const double*raw,const double*U,const double*received,double*out){
 double start=g4_seconds();NominalPort*p=(NominalPort*)vp;if(!p||!finite_array(raw,14)||!finite_array(U,3)||!finite_array(received,3))return error("INVALID_NOMINAL_INVERSE_INPUT");
 for(int j=0;j<3;j++){
  const Map*m=p->m+j;if(current_resource(m,received[j]))return 1;
  if(received[j]==0){out[j]=0;continue;}
  double lo=-received[j],hi=received[j],target=U[j]/p->p[2+j],flo,fhi,theta=raw[4*j],w=raw[4*j+1];
  if(nominal_torque(m,0,lo,theta,p->p[0],w,&flo)||nominal_torque(m,0,hi,theta,p->p[0],w,&fhi))return 1;
  if(flo>target+1e-8||fhi<target-1e-8||fhi<=flo)return error("NOMINAL_TORQUE_INVERSE_NOT_BRACKETED");
  double previous=flo;
  for(int k=1;k<=16;k++){double value;if(nominal_torque(m,0,lo+(hi-lo)*k/16,theta,p->p[0],w,&value))return 1;if(value<=previous)return error("NOMINAL_TORQUE_INVERSE_NONMONOTONE");previous=value;}
  for(int k=0;k<42;k++){double mid=(lo+hi)/2,value;if(nominal_torque(m,0,mid,theta,p->p[0],w,&value))return 1;if(value<target)lo=mid;else hi=mid;}
  out[j]=(lo+hi)/2;
 }p->stats[1]+=g4_seconds()-start;return 0;
}
static int nominal_pi(const NominalPort*p,const double*raw,const double*reference,const double*xi,double dt,double bus,double*out,double*next){
 if(!p||!finite_array(raw,14)||!finite_array(reference,3)||!finite_array(xi,6)||!isfinite(dt)||dt<=0||!isfinite(bus)||bus<=0)return error("INVALID_NOMINAL_PI_INPUT");
 for(int j=0;j<3;j++){
  const Map*m=p->m+j;double x[5]={raw[4*j+2],raw[4*j+3],m->p[14]*raw[4*j],p->p[0],raw[4*j+1]},f[12];if(field(m,x,f))return 1;
  double ed=-x[0],eq=reference[j]-x[1],nd=xi[2*j]+dt*p->p[8+j]*ed,nq=xi[2*j+1]+dt*p->p[8+j]*eq,we=m->p[14]*x[4];
  double propd=p->p[15]?p->p[12+j]*(f[3]*ed+f[4]*eq):p->p[5+j]*ed;
  double propq=p->p[15]?p->p[12+j]*(f[4]*ed+f[5]*eq):p->p[5+j]*eq;
  double rd=propd+nd+we*(-f[2]+f[7]),rq=propq+nq+we*(f[1]+f[8]);
  double norm=hypot(rd,rq),factor=fmin(1,(bus/sqrt(3))/fmax(norm,DBL_EPSILON));
  out[2*j]=factor*rd;out[2*j+1]=factor*rq;next[2*j]=nd+dt*p->p[11]*(out[2*j]-rd);next[2*j+1]=nq+dt*p->p[11]*(out[2*j+1]-rq);
 }return finite_array(out,6)&&finite_array(next,6)?0:error("NONFINITE_NOMINAL_PI_RESULT");
}
extern "C" G4_API int g4_nominal_pi3(const void*p,const double*raw,const double*reference,const double*xi,double dt,double bus,double*out,double*next){return nominal_pi((const NominalPort*)p,raw,reference,xi,dt,bus,out,next);}
/* Direct C callback executes all 60000 current updates without Python crossings. */
extern "C" G4_API int g4_nominal_current_callback(const double*raw,const double*reference,double dt,double bus,double*out,void*context){
 double start=g4_seconds();NominalPort*p=(NominalPort*)context;double next[6];if(!p||nominal_pi(p,raw,reference,p->xi,dt,bus,out,next))return 1;memcpy(p->xi,next,sizeof(next));p->stats[2]+=g4_seconds()-start;p->stats[3]+=1;return 0;
}
