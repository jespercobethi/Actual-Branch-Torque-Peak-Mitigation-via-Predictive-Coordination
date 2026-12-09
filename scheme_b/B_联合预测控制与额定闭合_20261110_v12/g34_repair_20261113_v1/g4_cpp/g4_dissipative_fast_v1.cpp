/* v1 conservative core stays byte-for-byte preserved and independently tested. */
#include "g4_backend_fast_v1.cpp"
/* Loss axes: uniform scenario T, Id, Iq, positive |omega_mechanical|.
   Values row-major [T,Id,Iq,omega, component], component=PM/stator/rotor core.
   Below first positive speed: P(w)=P(w0)*(w/w0)^2, tau(0)=0.
   This low-speed law is an explicit conditional reduction, not field evidence.
   Rotating MovingTorque is not used by this conservative-potential plant. */
struct LossGrid {int n[4];double ax[4][64];double*value;size_t count;};
struct LossPlant {Plant base;const LossGrid*loss[3];};
extern "C" G4_API void*g4_loss_create(const int32_t*n,const double*axes,const double*value){
 error_text[0]=0;if(!n||!axes||!value){error("INVALID_LOSS_GRID_INPUT");return NULL;}
 size_t count=3;int offset=0;
 for(int j=0;j<4;j++){if(n[j]<1||n[j]>64){error("INVALID_LOSS_GRID_SHAPE");return NULL;}count*=n[j];if(count>4194304){error("LOSS_GRID_TOO_LARGE");return NULL;}}
 if(!finite_array(value,(int)count)){error("NONFINITE_LOSS_GRID");return NULL;}
 for(size_t j=0;j<count;j++)if(value[j]<0){error("NONPASSIVE_NEGATIVE_LOSS");return NULL;}
 LossGrid*g=(LossGrid*)calloc(1,sizeof(LossGrid));if(!g){error("ALLOCATION_FAILURE");return NULL;}
 for(int j=0;j<4;j++){g->n[j]=n[j];for(int k=0;k<n[j];k++){double x=axes[offset++];if(!isfinite(x)||(k&&x<=g->ax[j][k-1])){free(g);error("ORDERED_FINITE_LOSS_AXES_REQUIRED");return NULL;}g->ax[j][k]=x;}}
 if(g->ax[3][0]<=0){free(g);error("FIRST_LOSS_SPEED_MUST_BE_POSITIVE");return NULL;}
 g->count=count;g->value=(double*)malloc(count*sizeof(double));if(!g->value){free(g);error("ALLOCATION_FAILURE");return NULL;}memcpy(g->value,value,count*sizeof(double));return g;
}
extern "C" G4_API void g4_loss_destroy(void*p){if(p){LossGrid*g=(LossGrid*)p;free(g->value);free(g);}}
static int loss_eval(const LossGrid*g,const double*x,double*out){
 if(!g||!finite_array(x,4))return error("NONFINITE_LOSS_STATE");
 int lo[4],hi[4];double fraction[4],speed=fabs(x[3]),scale=1;
 double values[4]={x[0],x[1],x[2],speed};
 if(speed<g->ax[3][0]){scale=speed/g->ax[3][0];scale*=scale;values[3]=g->ax[3][0];}
 for(int j=0;j<4;j++){
  if(values[j]<g->ax[j][0]||values[j]>g->ax[j][g->n[j]-1]){snprintf(error_text,sizeof(error_text),"LOSS_DOMAIN_AXIS_%d: %.17g not in [%.17g,%.17g]",j,values[j],g->ax[j][0],g->ax[j][g->n[j]-1]);return 1;}
  lo[j]=0;while(lo[j]<g->n[j]-2&&values[j]>=g->ax[j][lo[j]+1])lo[j]++;
  hi[j]=g->n[j]==1?lo[j]:lo[j]+1;fraction[j]=hi[j]==lo[j]?0:(values[j]-g->ax[j][lo[j]])/(g->ax[j][hi[j]]-g->ax[j][lo[j]]);
 }
 out[0]=out[1]=out[2]=0;
 for(int mask=0;mask<16;mask++){
  int index[4];double weight=1;
  for(int j=0;j<4;j++){bool high=(mask>>j)&1;index[j]=high?hi[j]:lo[j];weight*=high?fraction[j]:1-fraction[j];}
  size_t base=3*((((size_t)index[0]*g->n[1]+index[1])*g->n[2]+index[2])*g->n[3]+index[3]);
  for(int j=0;j<3;j++)out[j]+=weight*g->value[base+j]*scale;
 }
 double P=out[0]+out[1]+out[2];out[3]=speed==0?0:P/x[3];
 return finite_array(out,4)?0:error("NONFINITE_LOSS_RESULT");
}
extern "C" G4_API int g4_loss_evaluate(const void*g,const double*x,double*out){error_text[0]=0;return loss_eval((const LossGrid*)g,x,out);}
extern "C" G4_API void*g4_loss_plant_create(const void*base,const void*a,const void*b,const void*c){
 if(!base||!a||!b||!c){error("LOSS_PLANT_REQUIRES_EXPLICIT_THREE_LOSS_MODELS");return NULL;}
 LossPlant*p=(LossPlant*)malloc(sizeof(LossPlant));if(!p){error("ALLOCATION_FAILURE");return NULL;}
 p->base=*(const Plant*)base;p->loss[0]=(const LossGrid*)a;p->loss[1]=(const LossGrid*)b;p->loss[2]=(const LossGrid*)c;return p;
}
extern "C" G4_API void g4_loss_plant_destroy(void*p){free(p);}
/* Diagnostic[0:14] = conservative ledger, then PM3, stator3, rotor3,
   passive drag3, total passive noncopper W. Mechanical b/c/bbeta appear once. */
static int dissipative_rhs(const LossPlant*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double*dx,double*out){
 double d[27]={0};if(!p||rhs(&p->base,x,u,load,T,Tw,b,dx,d))return 1;
 for(int j=0;j<3;j++){
  double s[4]={T[j],x[4*j+2],x[4*j+3],x[4*j+1]},r[4];if(loss_eval(p->loss[j],s,r))return 1;
  dx[4*j+1]-=r[3]/p->base.p[j];d[14+j]=r[0];d[17+j]=r[1];d[20+j]=r[2];d[23+j]=r[3];d[26]+=r[0]+r[1]+r[2];
 }
 if(out)memcpy(out,d,sizeof(d));return 0;
}
extern "C" G4_API int g4_loss_rhs(const void*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double*dx,double*out){error_text[0]=0;return dissipative_rhs((const LossPlant*)p,x,u,load,T,Tw,b,dx,out);}
static int dissipative_rk4(const LossPlant*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double dt,int32_t sub,double*out){
 if(!out||!x||!isfinite(dt)||dt<=0||sub<1||sub>16)return error("INVALID_RK4_INPUT");
 double h=dt/sub,s[14],k1[14],k2[14],k3[14],k4[14],tmp[14];memcpy(s,x,sizeof(s));
 for(int n=0;n<sub;n++){
  if(dissipative_rhs(p,s,u,load,T,Tw,b,k1,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k1[j]/2;
  if(dissipative_rhs(p,tmp,u,load,T,Tw,b,k2,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k2[j]/2;
  if(dissipative_rhs(p,tmp,u,load,T,Tw,b,k3,NULL))return 1;for(int j=0;j<14;j++)tmp[j]=s[j]+h*k3[j];
  if(dissipative_rhs(p,tmp,u,load,T,Tw,b,k4,NULL))return 1;for(int j=0;j<14;j++)s[j]+=h*(k1[j]+2*k2[j]+2*k3[j]+k4[j])/6;
  if(!finite_array(s,14))return error("NONFINITE_RK4_STATE");
 }
 if(dissipative_rhs(p,s,u,load,T,Tw,b,k1,NULL))return 1;memcpy(out,s,sizeof(s));return 0;
}
extern "C" G4_API int g4_loss_rk4(const void*p,const double*x,const double*u,double load,const double*T,const double*Tw,const double*b,double dt,int32_t sub,double*out){error_text[0]=0;return dissipative_rk4((const LossPlant*)p,x,u,load,T,Tw,b,dt,sub,out);}
extern "C" G4_API int g4_loss_run(const void*vp,const G4Task*t,G4Outer outer,G4Current current,void*ctx,G4Trace*out){
 error_text[0]=0;const LossPlant*p=(const LossPlant*)vp;
 if(!p||!t||!out||!outer||!current||t->n<2||t->substeps<1||t->substeps>16||fabs(t->dt-.0001)>1e-14||!t->reference||!t->speed||!t->noise||!t->load||!t->true_capacity||!t->received_capacity||!t->Tpm||!t->Twinding||!t->x0||!out->state||!out->diagnostic||!out->requested||!out->applied||!out->voltage)return error("INVALID_DRIVER_INPUT");
 out->completed_states=0;out->completed_steps=0;out->failure_index=-1;
 if(!finite_array(t->x0,14))return error("NONFINITE_INITIAL_STATE");
 double T=t->Tpm[0];for(int k=0;k<t->n*3;k++)if(t->Tpm[k]!=T||t->Twinding[k]!=T)return error("V2_G4_REQUIRES_FIXED_UNIFORM_TEMPERATURE_PER_TASK");
 double x[14],frame[14],req[3]={0},applied[3],u[6],next[14],dx[14],diag[27];memcpy(x,t->x0,sizeof(x));
 for(int k=0;k<t->n;k++){
  memcpy(out->state+14*k,x,sizeof(x));out->completed_states=k+1;double zero[6]={0};
  if(dissipative_rhs(p,x,zero,t->load[k],t->Tpm+3*k,t->Twinding+3*k,t->friction?t->friction+3*k:NULL,dx,NULL)){out->failure_index=k;return 1;}
  if(k==t->n-1)return 0;
  for(int j=0;j<14;j++)frame[j]=x[j]+t->noise[14*k+j];if(!finite_array(frame,14)){out->failure_index=k;return error("NONFINITE_MEASURED_FRAME");}
  if(k%10==0){double ref[2]={t->reference[k],t->speed[k]};if(!finite_array(ref,2)||!finite_array(t->received_capacity+3*k,3)){out->failure_index=k;return error("NONFINITE_PUBLIC_INPUT");}if(outer(frame,ref,t->received_capacity+3*k,req,ctx)){out->failure_index=k;return error("OUTER_CALLBACK_FAILURE");}if(!finite_array(req,3)){out->failure_index=k;return error("INVALID_OUTER_REQUEST");}}
  for(int j=0;j<3;j++){double cap=t->true_capacity[3*k+j];if(!isfinite(cap)||cap<0){out->failure_index=k;return error("INVALID_TRUE_CAPACITY");}applied[j]=fmax(-cap,fmin(cap,req[j]));}
  if(current(frame,applied,t->dt,p->base.p[17],u,ctx)){out->failure_index=k;return error("CURRENT_CALLBACK_FAILURE");}
  if(!finite_array(u,6)){out->failure_index=k;return error("INVALID_PI_VOLTAGE");}
  for(int j=0;j<3;j++)if(hypot(u[2*j],u[2*j+1])>p->base.p[17]/sqrt(3)+1e-10){out->failure_index=k;return error("CURRENT_PORT_PHYSICAL_BUS_LIMIT_FAILURE");}
  const double*b=t->friction?t->friction+3*k:NULL;
  if(dissipative_rhs(p,x,u,t->load[k],t->Tpm+3*k,t->Twinding+3*k,b,dx,diag)||dissipative_rk4(p,x,u,t->load[k],t->Tpm+3*k,t->Twinding+3*k,b,t->dt,t->substeps,next)){out->failure_index=k;return 1;}
  memcpy(out->diagnostic+27*k,diag,sizeof(diag));memcpy(out->requested+3*k,req,sizeof(req));memcpy(out->applied+3*k,applied,sizeof(applied));memcpy(out->voltage+6*k,u,sizeof(u));memcpy(x,next,sizeof(x));out->completed_steps=k+1;
 }
 return 0;
}
