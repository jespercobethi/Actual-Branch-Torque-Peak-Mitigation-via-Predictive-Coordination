/* Independent G34 backend. No old G1/G2 source or cache is included here. */
#include "g4_backend.h"
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <float.h>

static thread_local char error_text[512];
static int error(const char*s){snprintf(error_text,sizeof(error_text),"%s",s);return 1;}
static bool finite_array(const double*x,int n){if(!x)return false;for(int i=0;i<n;i++)if(!isfinite(x[i]))return false;return true;}
extern "C" G4_API const char*g4_last_error(void){return error_text;}
struct Map {int32_t nt,np,nh;int32_t terms[256][4],harmonics[256],harmonic_index[256];double c[16][256],temp[16],p[17];};
struct Plant {Map m[3];double p[18];};
static double power_derivative(double x,int n,int d){if(n<d)return 0;double r=1;for(int k=0;k<d;k++)r*=n-k;for(int k=0;k<n-d;k++)r*=x;return r;}
static double basis(const Map*m,int j,double id,double iq,double theta,int di=0,int dq=0,int dtheta=0){
 const int32_t*t=m->terms[j];double xd=(id-m->p[0])/m->p[2],xq=(iq-m->p[1])/m->p[3];
 double angle=t[2]*theta+dtheta*1.5707963267948966192313216916398;
 double a=t[3]?sin(angle):cos(angle);for(int k=0;k<dtheta;k++)a*=t[2];
 double norm=1;for(int k=0;k<di;k++)norm*=m->p[2];for(int k=0;k<dq;k++)norm*=m->p[3];
 return power_derivative(xd,t[0],di)*power_derivative(xq,t[1],dq)*a/norm;
}
extern "C" G4_API void*g4_model_create(int32_t nt,int32_t np,const int32_t*terms,const double*c,const double*T,const double*p){
 error_text[0]=0;
 if(nt<1||nt>256||np<1||np>16||!terms||!finite_array(c,nt*np)||!finite_array(T,np)||!finite_array(p,17)){error("INVALID_MODEL_SHAPE_OR_FINITE");return NULL;}
 if(p[2]<=0||p[3]<=0||p[12]<=0||p[13]<0||p[14]<=0||p[15]<=0){error("INVALID_MODEL_NORMALIZATION_OR_PHYSICS");return NULL;}
 for(int j=0;j<4;j++)if(p[4+2*j]>p[5+2*j]){error("INVALID_FIELD_DOMAIN");return NULL;}
 for(int j=1;j<np;j++)if(T[j]<=T[j-1]){error("ORDERED_TEMPERATURE_PLANES_REQUIRED");return NULL;}
 if(p[8]<T[0]||p[9]>T[np-1]){error("TEMPERATURE_DOMAIN_OUTSIDE_PLANES");return NULL;}
 for(int j=0;j<nt;j++)if(terms[4*j]<0||terms[4*j]>12||terms[4*j+1]<0||terms[4*j+1]>12||terms[4*j+2]<0||terms[4*j+2]>10000||(terms[4*j+3]!=0&&terms[4*j+3]!=1)){error("INVALID_SCALAR_POTENTIAL_BASIS");return NULL;}
 Map*m=(Map*)calloc(1,sizeof(Map));if(!m){error("ALLOCATION_FAILURE");return NULL;}m->nt=nt;m->np=np;
 memcpy(m->terms,terms,nt*4*sizeof(int32_t));memcpy(m->temp,T,np*sizeof(double));memcpy(m->p,p,17*sizeof(double));
 for(int j=0;j<nt;j++){int h=terms[4*j+2],k=0;while(k<m->nh&&m->harmonics[k]!=h)k++;if(k==m->nh)m->harmonics[m->nh++]=h;m->harmonic_index[j]=k;}
 for(int k=0;k<np;k++)memcpy(m->c[k],c+nt*k,nt*sizeof(double));return m;
}
extern "C" G4_API void g4_model_destroy(void*p){free(p);}
static int field(const Map*m,const double*x,double*out){
 if(!m||!finite_array(x,5))return error("NONFINITE_FIELD_STATE");
 const int positions[4]={0,1,3,4};const char*names[4]={"id_A","iq_A","temperature_C","omega_rad_s"};
 for(int j=0;j<4;j++)if(x[positions[j]]<m->p[4+2*j]||x[positions[j]]>m->p[5+2*j]){snprintf(error_text,sizeof(error_text),"FIELD_DOMAIN_%s: value=%.17g; allowed=[%.17g,%.17g]",names[j],x[positions[j]],m->p[4+2*j],m->p[5+2*j]);return 1;}
 if(hypot(x[0],x[1])>m->p[12])return error("FIELD_DOMAIN_CURRENT_NORM");
 double T=x[3];if(T<m->temp[0]||T>m->temp[m->np-1])return error("FIELD_DOMAIN_TEMPERATURE");
 int k=0;while(k<m->np-2&&T>=m->temp[k+1])k++;double slope=0,coef=0;
 memset(out,0,12*sizeof(double));
 double pd[13],pq[13],hc[256],hs[256],sd=m->p[2],sq=m->p[3];pd[0]=pq[0]=1;
 double xd=(x[0]-m->p[0])/sd,xq=(x[1]-m->p[1])/sq;
 for(int j=1;j<13;j++){pd[j]=pd[j-1]*xd;pq[j]=pq[j-1]*xq;}
 for(int j=0;j<m->nh;j++){double h=m->harmonics[j];hc[j]=h?cos(h*x[2]):1;hs[j]=h?sin(h*x[2]):0;}
 for(int j=0;j<m->nt;j++){
  slope=m->np==1?0:(m->c[k+1][j]-m->c[k][j])/(m->temp[k+1]-m->temp[k]);coef=m->c[k][j]+(T-m->temp[k])*slope;
  int a=m->terms[j][0],b=m->terms[j][1],h=m->terms[j][2],kind=m->terms[j][3],ix=m->harmonic_index[j];
  double angular=kind?hs[ix]:hc[ix],angular_d=h*(kind?hc[ix]:-hs[ix]);
  double polynomial=pd[a]*pq[b],dd=a?((double)a*pd[a-1]*pq[b]/sd):0,qq=b?((double)b*pd[a]*pq[b-1]/sq):0;
  double ddd=a>=2?((double)a*(a-1)*pd[a-2]*pq[b]/(sd*sd)):0;
  double qqq=b>=2?((double)b*(b-1)*pd[a]*pq[b-2]/(sq*sq)):0;
  double ddq=a&&b?((double)a*b*pd[a-1]*pq[b-1]/(sd*sq)):0;
  out[0]+=polynomial*angular*coef;out[1]+=dd*angular*coef;out[2]+=qq*angular*coef;
  out[3]+=ddd*angular*coef;out[4]+=ddq*angular*coef;out[5]+=qqq*angular*coef;
  out[6]+=polynomial*angular_d*coef;out[7]+=dd*angular_d*coef;out[8]+=qq*angular_d*coef;
  out[9]+=polynomial*angular*slope;out[10]+=dd*angular*slope;out[11]+=qq*angular*slope;
 }
 double minimum=.5*(out[3]+out[5]-hypot(out[3]-out[5],2*out[4]));
 if(!finite_array(out,12))return error("NONFINITE_FIELD_RESULT");
 if(minimum<=m->p[13])return error("NONPOSITIVE_DIFFERENTIAL_ENERGY_HESSIAN");return 0;
}
extern "C" G4_API int g4_field(const void*m,const double*x,double*out){error_text[0]=0;if(!out)return error("NULL_OUTPUT");return field((const Map*)m,x,out);}
static int electrical(const Map*m,const double*x,double*out){
 if(!m||!finite_array(x,9))return error("INVALID_ELECTRICAL_INPUT");
 if(x[7]!=0)return error("VARIABLE_PM_TEMPERATURE_REQUIRES_INDEPENDENT_PHYSICAL_POTENTIAL_DATUM");
 double v[5]={x[0],x[1],x[4],x[5],x[6]};if(field(m,v,out))return 1;
 double R=m->p[15]*(1+m->p[16]*(x[8]-20));if(R<=0)return error("NONPOSITIVE_WINDING_RESISTANCE");
 double we=m->p[14]*x[6],rd=x[2]-R*x[0]+we*out[2]-we*out[7],rq=x[3]-R*x[1]-we*out[1]-we*out[8];
 double det=out[3]*out[5]-out[4]*out[4];if(!isfinite(det)||det<=0)return error("SINGULAR_DIFFERENTIAL_HESSIAN");
 out[12]=(out[5]*rd-out[4]*rq)/det;out[13]=(out[3]*rq-out[4]*rd)/det;
 out[14]=1.5*m->p[14]*(out[1]*x[1]-out[2]*x[0]+out[6]);
 out[15]=1.5*(x[0]*out[1]+x[1]*out[2]-out[0]);out[16]=1.5*R*(x[0]*x[0]+x[1]*x[1]);out[17]=1.5*(x[0]*x[2]+x[1]*x[3]);
 double dld=out[3]*out[12]+out[4]*out[13]+we*out[7],dlq=out[4]*out[12]+out[5]*out[13]+we*out[8];
 out[18]=1.5*(x[0]*dld+x[1]*dlq-we*out[6]);out[19]=0;out[20]=out[17]-out[16]-out[14]*x[6]-out[18];
 return finite_array(out,21)?0:error("NONFINITE_ELECTRICAL_RESULT");
}
extern "C" G4_API int g4_electrical(const void*m,const double*x,double*out){error_text[0]=0;if(!out)return error("NULL_OUTPUT");return electrical((const Map*)m,x,out);}
extern "C" G4_API void*g4_plant_create(const void*a,const void*b,const void*c,const double*p){
 error_text[0]=0;if(!a||!b||!c||!finite_array(p,18)){error("INVALID_PLANT_INPUT");return NULL;}
 for(int j=0;j<3;j++)if(p[j]<=0||p[3+j]<0||p[6+j]<=0||p[9+j]<=0||p[12+j]<0){error("INVALID_PLANT_MECHANICS");return NULL;}
 if(p[15]<=0||p[16]<0||p[17]<=0){error("INVALID_BLADE_OR_BUS");return NULL;}
 Plant*q=(Plant*)malloc(sizeof(Plant));if(!q){error("ALLOCATION_FAILURE");return NULL;}
 q->m[0]=*(const Map*)a;q->m[1]=*(const Map*)b;q->m[2]=*(const Map*)c;memcpy(q->p,p,18*sizeof(double));return q;
}
extern "C" G4_API void g4_plant_destroy(void*p){free(p);}
static int rhs(const Plant*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double*dx,double*diag){
 if(!p||!finite_array(x,14)||!finite_array(u,6)||!finite_array(T,3)||!finite_array(Tw,3)||!isfinite(load)||(b&&!finite_array(b,3)))return error("NONFINITE_PLANT_INPUT");
 double d[14]={0},sum=0,energy=.5*p->p[15]*x[13]*x[13],viscous=p->p[16]*x[13]*x[13];
 for(int j=0;j<3;j++){
  const double*q=x+4*j;double J=p->p[j],bj=b?b[j]:p->p[3+j],N=p->p[6+j],k=p->p[9+j],c=p->p[12+j];
  if(bj<0)return error("NEGATIVE_ACTUAL_FRICTION");
  double rel=q[0]/N-x[12],dv=q[1]/N-x[13],tau=k*rel+c*dv,em[21];
  double e[9]={q[2],q[3],u[2*j],u[2*j+1],p->m[j].p[14]*q[0],T[j],q[1],0,Tw[j]};
  if(electrical(&p->m[j],e,em))return 1;
  dx[4*j]=q[1];dx[4*j+1]=(em[14]-tau/N-bj*q[1])/J;dx[4*j+2]=em[12];dx[4*j+3]=em[13];sum+=tau;
  d[j]=tau;d[3+j]=em[14];energy+=em[15]+.5*J*q[1]*q[1]+.5*k*rel*rel;viscous+=bj*q[1]*q[1]+c*dv*dv;
  d[7]+=em[17];d[8]+=em[16];d[11]+=em[19];d[12]+=em[18];d[13]+=em[20];
 }
 dx[12]=x[13];dx[13]=(sum-load-p->p[16]*x[13])/p->p[15];d[6]=energy;d[9]=viscous;d[10]=load*x[13];
 if(!finite_array(dx,14)||!finite_array(d,14))return error("NONFINITE_PLANT_RESULT");if(diag)memcpy(diag,d,14*sizeof(double));return 0;
}
extern "C" G4_API int g4_rhs(const void*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double*dx,double*diag){error_text[0]=0;if(!dx)return error("NULL_OUTPUT");return rhs((const Plant*)p,x,u,load,T,Tw,b,dx,diag);}
static int rk4(const Plant*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double dt,int32_t sub,double*out){
 if(!out||!x||!isfinite(dt)||dt<=0||sub<1||sub>16)return error("INVALID_RK4_INPUT");
 double h=dt/sub,s[14],k1[14],k2[14],k3[14],k4[14],tmp[14];memcpy(s,x,sizeof(s));
 for(int32_t n=0;n<sub;n++){
  if(rhs(p,s,u,load,T,Tw,b,k1,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k1[j]/2;
  if(rhs(p,tmp,u,load,T,Tw,b,k2,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k2[j]/2;
  if(rhs(p,tmp,u,load,T,Tw,b,k3,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k3[j];
  if(rhs(p,tmp,u,load,T,Tw,b,k4,NULL))return 1;for(int j=0;j<14;j++)s[j]+=h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  if(!finite_array(s,14))return error("NONFINITE_RK4_STATE");
 }
 /* Final state participates in all domain/current checks. No projection. */
 if(rhs(p,s,u,load,T,Tw,b,k1,NULL))return 1;memcpy(out,s,sizeof(s));return 0;
}
extern "C" G4_API int g4_rk4(const void*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double dt,int32_t sub,double*out){error_text[0]=0;return rk4((const Plant*)p,x,u,load,T,Tw,b,dt,sub,out);}
extern "C" G4_API int g4_run(const void*vp,const G4Task*t,G4Outer outer,G4Current current,void*ctx,G4Trace*out){
 error_text[0]=0;const Plant*p=(const Plant*)vp;
 if(!p||!t||!out||!outer||!current||t->n<2||t->substeps<1||t->substeps>16||fabs(t->dt-.0001)>1e-14||!t->reference||!t->speed||!t->noise||!t->load||!t->true_capacity||!t->received_capacity||!t->Tpm||!t->Twinding||!t->x0||!out->state||!out->diagnostic||!out->requested||!out->applied||!out->voltage)return error("INVALID_DRIVER_INPUT");
 out->completed_states=0;out->completed_steps=0;out->failure_index=-1;
 if(!finite_array(t->x0,14))return error("NONFINITE_INITIAL_STATE");
 double T=t->Tpm[0];for(int k=0;k<t->n*3;k++)if(t->Tpm[k]!=T||t->Twinding[k]!=T)return error("V2_G4_REQUIRES_FIXED_UNIFORM_TEMPERATURE_PER_TASK");
 double x[14],frame[14],req[3]={0},applied[3],u[6],next[14],dx[14],diag[14];memcpy(x,t->x0,sizeof(x));
 for(int k=0;k<t->n;k++){
  memcpy(out->state+14*k,x,sizeof(x));out->completed_states=k+1;
  double zero[6]={0};if(rhs(p,x,zero,t->load[k],t->Tpm+3*k,t->Twinding+3*k,t->friction?t->friction+3*k:NULL,dx,NULL)){out->failure_index=k;return 1;}
  if(k==t->n-1)return 0;
  for(int j=0;j<14;j++)frame[j]=x[j]+t->noise[14*k+j];if(!finite_array(frame,14)){out->failure_index=k;return error("NONFINITE_MEASURED_FRAME");}
  if(k%10==0){double ref[2]={t->reference[k],t->speed[k]};if(!finite_array(ref,2)||!finite_array(t->received_capacity+3*k,3)){out->failure_index=k;return error("NONFINITE_PUBLIC_INPUT");}if(outer(frame,ref,t->received_capacity+3*k,req,ctx)){out->failure_index=k;return error("OUTER_CALLBACK_FAILURE");}if(!finite_array(req,3)){out->failure_index=k;return error("INVALID_OUTER_REQUEST");}}
  for(int j=0;j<3;j++){double cap=t->true_capacity[3*k+j];if(!isfinite(cap)||cap<0){out->failure_index=k;return error("INVALID_TRUE_CAPACITY");}applied[j]=fmax(-cap,fmin(cap,req[j]));}
  if(current(frame,applied,t->dt,p->p[17],u,ctx)){out->failure_index=k;return error("CURRENT_CALLBACK_FAILURE");}
  if(!finite_array(u,6)){out->failure_index=k;return error("INVALID_PI_VOLTAGE");}
  for(int j=0;j<3;j++)if(hypot(u[2*j],u[2*j+1])>p->p[17]/sqrt(3)+1e-10){out->failure_index=k;return error("CURRENT_PORT_PHYSICAL_BUS_LIMIT_FAILURE");}
  const double*b=t->friction?t->friction+3*k:NULL;
  if(rhs(p,x,u,t->load[k],t->Tpm+3*k,t->Twinding+3*k,b,dx,diag)||rk4(p,x,u,t->load[k],t->Tpm+3*k,t->Twinding+3*k,b,t->dt,t->substeps,next)){out->failure_index=k;return 1;}
  memcpy(out->diagnostic+14*k,diag,sizeof(diag));memcpy(out->requested+3*k,req,sizeof(req));memcpy(out->applied+3*k,applied,sizeof(applied));memcpy(out->voltage+6*k,u,sizeof(u));memcpy(x,next,sizeof(x));out->completed_steps=k+1;
 }
 return 0;
}
