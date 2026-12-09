/* Fixed Mf closed-loop simulator. Controller sources are included unchanged.
   True parameters / future exogenous profiles are local to this simulator;
   only CURRENT measured frame/reference/received capacity reach the controller. */
#include "../runtime/controller_cached_timer.c"
#include <float.h>
#include "../native/monitor_coefficients.h"
typedef struct {double Rs[3],Ld[3],Lq[3],psi[3],J[3],b[3],N[3],k[3],c[3],pole,Jb,bb,bus;} TrueP;
typedef struct {uint32_t n,no,sub,pg,nm,nw;double dt;TrueP t;double *p,*model,*ml,*mt,*x0,*time,*ref,*speed,*noise,*load,*ct,*cr,*bp;uint32_t*starts;} Input;
typedef struct {double*x,*tau,*Te,*energy,*y,*u,*raw,*ireq,*iap,*sat,*power,*z,*mon,*delta,*lo,*hi,*timing,*wtau,*wcheck,*narrowlo,*narrowhi,*domain;} Output;
static double* allocd(size_t n){double*p=calloc(n,sizeof(double));if(!p){fprintf(stderr,"allocation failed\n");exit(80);}return p;}
static void load_input(const char*path,Input*a){
 FILE*f=fopen(path,"rb");if(!f)exit(81);char magic[8];uint32_t h[6];read_exact(f,magic,8);read_exact(f,h,24);if(memcmp(magic,"B4SIM001",8))exit(82);
 a->n=h[0];a->no=h[1];a->sub=h[2];a->pg=h[3];a->nm=h[4];a->nw=h[5];read_exact(f,&a->dt,8);
 if(a->n<2||a->n>1000000||(a->n-1)!=10*a->no||a->pg!=PG_COUNT||a->nm!=450||a->sub<1||a->sub>16||a->nw>1000||fabs(a->dt-.0001)>1e-14)exit(83);
 double*fields[]={a->t.Rs,a->t.Ld,a->t.Lq,a->t.psi,a->t.J,a->t.b,a->t.N,a->t.k,a->t.c};int j;
 for(j=0;j<9;j++)read_exact(f,fields[j],24);double scalars[4];read_exact(f,scalars,32);a->t.pole=scalars[0];a->t.Jb=scalars[1];a->t.bb=scalars[2];a->t.bus=scalars[3];
 a->p=read_doubles(f,a->pg);a->model=read_doubles(f,450);a->ml=read_doubles(f,10);a->mt=read_doubles(f,10);a->x0=read_doubles(f,14);
 a->time=read_doubles(f,a->n);a->ref=read_doubles(f,a->n);a->speed=read_doubles(f,a->no);a->noise=read_doubles(f,14*(size_t)a->n);a->load=read_doubles(f,a->n);a->ct=read_doubles(f,3*(size_t)a->n);a->cr=read_doubles(f,3*(size_t)a->n);a->bp=read_doubles(f,3*(size_t)a->n);
 a->starts=malloc(4*a->nw);if(!a->starts)exit(80);read_exact(f,a->starts,4*a->nw);if(fgetc(f)!=EOF)exit(84);fclose(f);
 for(j=0;j<(int)a->nw;j++)if(a->starts[j]+300>=a->n||a->starts[j]%10)exit(85);
}
static Output allocate_output(const Input*a){
 Output o;size_t n=a->n,s=n-1,c=a->no,w=a->nw;
 o.x=allocd(14*n);o.tau=allocd(3*n);o.Te=allocd(3*n);o.energy=allocd(n);o.y=allocd(14*n);o.u=allocd(6*s);o.raw=allocd(6*s);o.ireq=allocd(3*s);o.iap=allocd(3*s);o.sat=allocd(3*s);o.power=allocd(3*n);
 o.z=allocd(DG_COUNT*c);o.mon=allocd(15*c);o.delta=allocd(15*c);o.lo=allocd(15*c);o.hi=allocd(15*c);o.timing=allocd(c);o.wtau=allocd(903*w);o.wcheck=allocd(w);o.narrowlo=allocd(15*c);o.narrowhi=allocd(15*c);o.domain=allocd(10*c);return o;
}
static void rhs(const double*x,const double*u,const TrueP*p,const double*b,double M,double*dx,double*torque,double*em,double*energy,double*power){
 double tau[3],Te[3],delta[3],dv[3],sTau=0,sJ=0,sK=0,sL=0,sR=0,sB=0,sC=0,sP=0;int i;
 for(i=0;i<3;i++){
  double theta=x[4*i],w=x[4*i+1],id=x[4*i+2],iq=x[4*i+3],we=p->pole*w;
  delta[i]=theta/p->N[i]-x[12];dv[i]=w/p->N[i]-x[13];tau[i]=p->k[i]*delta[i]+p->c[i]*dv[i];Te[i]=1.5*p->pole*(p->psi[i]*iq+(p->Ld[i]-p->Lq[i])*id*iq);
  dx[4*i]=w;dx[4*i+1]=(Te[i]-tau[i]/p->N[i]-b[i]*w)/p->J[i];dx[4*i+2]=(u[2*i]-p->Rs[i]*id+we*p->Lq[i]*iq)/p->Ld[i];dx[4*i+3]=(u[2*i+1]-p->Rs[i]*iq-we*(p->Ld[i]*id+p->psi[i]))/p->Lq[i];sTau+=tau[i];
  if(torque)torque[i]=tau[i];if(em)em[i]=Te[i];
  if(energy){sJ+=p->J[i]*w*w;sK+=p->k[i]*delta[i]*delta[i];sL+=p->Ld[i]*id*id+p->Lq[i]*iq*iq;}
  if(power){sR+=p->Rs[i]*(id*id+iq*iq);sB+=b[i]*w*w;sC+=p->c[i]*dv[i]*dv[i];sP+=u[2*i]*id+u[2*i+1]*iq;}
 }
 dx[12]=x[13];dx[13]=(sTau-M-p->bb*x[13])/p->Jb;
 if(energy)*energy=((.5*sJ+.5*p->Jb*x[13]*x[13])+.5*sK)+.75*sL;
 if(power){power[0]=1.5*sP;power[1]=((1.5*sR+sB)+sC)+p->bb*x[13]*x[13];power[2]=M*x[13];}
}
static void integrate(double*x,const double*u,const TrueP*p,const double*b,double M,double dt,uint32_t sub){
 double h=dt/sub,k1[14],k2[14],k3[14],k4[14],tmp[14];uint32_t s;int i;
 for(s=0;s<sub;s++){
  rhs(x,u,p,b,M,k1,0,0,0,0);for(i=0;i<14;i++)tmp[i]=x[i]+h*k1[i]/2;
  rhs(tmp,u,p,b,M,k2,0,0,0,0);for(i=0;i<14;i++)tmp[i]=x[i]+h*k2[i]/2;
  rhs(tmp,u,p,b,M,k3,0,0,0,0);for(i=0;i<14;i++)tmp[i]=x[i]+h*k3[i];
  rhs(tmp,u,p,b,M,k4,0,0,0,0);for(i=0;i<14;i++){x[i]=x[i]+(h/6)*(((k1[i]+2*k2[i])+2*k3[i])+k4[i]);if(!isfinite(x[i]))exit(86);}
 }
}
static void control_full(double*raw,double*ref,double*reported,const Input*a,double*state,size_t*ns,double*ms,size_t*nms,double*iq,double*z,double*mon,double*delta){
 const int order[14]={0,4,8,1,5,9,2,6,10,3,7,11,12,13};double grouped[14],weight=1;mxArray v[8],*out[4];const mxArray*in[8];int i;
 for(i=0;i<14;i++)grouped[i]=raw[order[i]];
 v[0]=b4_view(grouped,14);v[1]=b4_view(ref,2);v[2]=b4_view(reported,3);v[3]=b4_view(a->p,PG_COUNT);v[4]=b4_view(a->model,450);v[5]=b4_view(state,*ns);for(i=0;i<6;i++)in[i]=v+i;
 b4_reset();b4_actor_gateway(3,out,6,in);memcpy(iq,out[0]->data,24);*ns=out[1]->n;if(*ns>512)exit(87);memcpy(state,out[1]->data,8*(*ns));memcpy(z,out[2]->data,8*DG_COUNT);
 v[0]=b4_view(raw,14);v[1]=b4_view(z+DG_TAUHAT,3);v[2]=b4_view(z+DG_PREDICTOR_LOAD,1);v[3]=b4_view(z+DG_U,3);v[4]=b4_view(a->p,PG_COUNT);v[5]=b4_view(a->model,450);v[6]=b4_view(ms,*nms);v[7]=b4_view(&weight,1);for(i=0;i<8;i++)in[i]=v+i;

 /* Same causal complementary estimator, reused frozen actor propagation. */
 double dx_fast[3],next_ms[3];
 for(i=0;i<3;i++){
  double rel=raw[4*i+1]/a->p[PG_N+i]-raw[13];
  double elastic=a->p[PG_K+i]*(raw[4*i]/a->p[PG_N+i]-raw[12])+a->p[PG_C+i]*rel;
  next_ms[i]=*nms?a->p[PG_ALPHA_OBS]*ms[i]+(1-a->p[PG_ALPHA_OBS])*elastic:elastic;
  dx_fast[i]=(elastic-next_ms[i])/a->p[PG_K+i];
 }
 for(i=0;i<15;i++){double change=0;for(int j=0;j<3;j++)change+=a->model[i+15*j]*dx_fast[j];delta[i]=change;mon[i]=z[DG_PREDICTIONS+i]+change;}
 memcpy(ms,next_ms,24);*nms=3;

}
static void current_full(double*frame,double*iq,const Input*a,double*xi,double*u,double*raw,double*sat){
 mxArray v[5],*out[4];const mxArray*in[5];int i;double dt=a->dt;
 v[0]=b4_view(frame,14);v[1]=b4_view(iq,3);v[2]=b4_view(a->p,PG_COUNT);v[3]=b4_view(xi,6);v[4]=b4_view(&dt,1);for(i=0;i<5;i++)in[i]=v+i;
 b4_reset();b4_current_gateway(4,out,5,in);memcpy(u,out[0]->data,48);memcpy(xi,out[1]->data,48);memcpy(raw,out[2]->data,48);memcpy(sat,out[3]->data,24);
 if(a->t.bus!=a->p[PG_UDC])for(i=0;i<3;i++){
  double befored=u[2*i],beforeq=u[2*i+1],factor=fmin(1,(a->t.bus/sqrt(3))/fmax(hypot(befored,beforeq),DBL_EPSILON));u[2*i]*=factor;u[2*i+1]*=factor;
  xi[2*i]+=dt*a->p[PG_KAW_I]*(u[2*i]-befored);xi[2*i+1]+=dt*a->p[PG_KAW_I]*(u[2*i+1]-beforeq);sat[i]=sat[i]||(factor<1-1e-12);
 }
}
static volatile uint64_t csim_numeric_sink;
static uint64_t consume_double(uint64_t h,double v){uint64_t bits;memcpy(&bits,&v,8);return (h^bits)*1099511628211ULL;}
static void simulate(const Input*a,Output*o){
 double x[14],state[512]={0},ms[3]={0},xi[6]={0},iq[3]={0},zero[6]={0},begin=0;size_t ns=0,nms=0;uint32_t k;int i,j;
 memcpy(x,a->x0,112);
 for(k=0;k<a->n;k++){
  if(k%10==0&&k<a->n-1)begin=clock_ms();double b[3],frame[14],tau[3],Te[3],dx[14],en;
  for(i=0;i<3;i++)b[i]=a->bp[k+a->n*i];for(i=0;i<14;i++){o->x[k+a->n*i]=x[i];frame[i]=x[i]+a->noise[k+a->n*i];o->y[k+a->n*i]=frame[i];}
  rhs(x,zero,&a->t,b,a->load[k],dx,tau,Te,&en,0);o->energy[k]=en;for(i=0;i<3;i++){o->tau[k+a->n*i]=tau[i];o->Te[k+a->n*i]=Te[i];}
  if(k==a->n-1){for(i=0;i<3;i++)o->power[k+a->n*i]=NAN;break;}
  if(k%10==0){
   uint32_t mi=k/10;double ref[2]={a->ref[k],a->speed[mi]},reported[3],z[DG_COUNT],mon[15],delta[15];for(i=0;i<3;i++)reported[i]=a->cr[k+a->n*i];
   control_full(frame,ref,reported,a,state,&ns,ms,&nms,iq,z,mon,delta);
   for(i=0;i<DG_COUNT;i++)o->z[mi+a->no*i]=z[i];
   int context=(int)z[DG_CONTEXT]-1;if(context<0||context>1)exit(88);
   for(j=0;j<5;j++)for(i=0;i<3;i++){
    int n=3*j+i;double legacy=z[DG_PREDICTIONS+n],ml=a->ml[2*j+context],mt=a->mt[2*j+context];o->mon[mi+a->no*n]=mon[n];o->delta[mi+a->no*n]=delta[n];o->lo[mi+a->no*n]=fmin(legacy-ml,mon[n]-mt);o->hi[mi+a->no*n]=fmax(legacy+ml,mon[n]+mt);o->narrowlo[mi+a->no*n]=mon[n]-B10_GAMMA*mt;o->narrowhi[mi+a->no*n]=mon[n]+B10_GAMMA*mt;
   }
   double feature[10]={z[DG_RAW_ERROR_DEG],z[DG_SPEED_DEG_S],fmin(reported[0],fmin(reported[1],reported[2])),fmax(reported[0],fmax(reported[1],reported[2])),z[DG_SLOW_UTIL],z[DG_CONSISTENCY],0,0,fabs(z[DG_FAST_SUPPORT])/fmax(z[DG_CAPACITY_SUM],1),0};
   for(i=0;i<3;i++){feature[6]=fmax(feature[6],hypot(frame[4*i+2],frame[4*i+3]));feature[7]=fmax(feature[7],fabs(z[DG_TAUHAT+i]));feature[9]=fmax(feature[9],fabs(delta[i]));}
   for(i=0;i<10;i++)o->domain[mi+a->no*i]=!isfinite(feature[i])||!isfinite(B10_MIN[context][i])||!isfinite(B10_MAX[context][i])?2:(feature[i]<B10_MIN[context][i]||feature[i]>B10_MAX[context][i]?1:0);
  }
  double applied[3],u[6],raw[6],sat[3],power[3];size_t steps=a->n-1;
  for(i=0;i<3;i++){applied[i]=g1_clip(iq[i],-a->ct[k+a->n*i],a->ct[k+a->n*i]);o->ireq[k+steps*i]=iq[i];o->iap[k+steps*i]=applied[i];}
  current_full(frame,applied,a,xi,u,raw,sat);for(i=0;i<6;i++){o->u[k+steps*i]=u[i];o->raw[k+steps*i]=raw[i];}for(i=0;i<3;i++)o->sat[k+steps*i]=sat[i];
  rhs(x,u,&a->t,b,a->load[k],dx,0,0,0,power);for(i=0;i<3;i++)o->power[k+a->n*i]=power[i];
  integrate(x,u,&a->t,b,a->load[k],a->dt,a->sub);
  if(k%10==9){
   /*Consume EVERY periodproduct before timestamp; no dead-code sinking past
     the timer. This validation-only checksum overhead is INCLUDED. */
   uint64_t checksum=1469598103934665603ULL;uint32_t mi=k/10,r;size_t col;int j;
   for(j=0;j<14;j++)checksum=consume_double(checksum,x[j]);
   for(col=0;col<ns;col++)checksum=consume_double(checksum,state[col]);
   for(j=0;j<6;j++)checksum=consume_double(checksum,xi[j]);
   for(j=0;j<3;j++){checksum=consume_double(checksum,ms[j]);checksum=consume_double(checksum,iq[j]);}
   for(j=0;j<DG_COUNT;j++)checksum=consume_double(checksum,o->z[mi+a->no*j]);
   for(j=0;j<15;j++){checksum=consume_double(checksum,o->mon[mi+a->no*j]);checksum=consume_double(checksum,o->delta[mi+a->no*j]);checksum=consume_double(checksum,o->lo[mi+a->no*j]);checksum=consume_double(checksum,o->hi[mi+a->no*j]);}
   for(j=0;j<15;j++){checksum=consume_double(checksum,o->narrowlo[mi+a->no*j]);checksum=consume_double(checksum,o->narrowhi[mi+a->no*j]);}
   for(j=0;j<10;j++)checksum=consume_double(checksum,o->domain[mi+a->no*j]);
   for(r=k-9;r<=k;r++){
    for(j=0;j<14;j++){checksum=consume_double(checksum,o->x[r+a->n*j]);checksum=consume_double(checksum,o->y[r+a->n*j]);}
    for(j=0;j<3;j++){checksum=consume_double(checksum,o->tau[r+a->n*j]);checksum=consume_double(checksum,o->Te[r+a->n*j]);checksum=consume_double(checksum,o->power[r+a->n*j]);checksum=consume_double(checksum,o->ireq[r+steps*j]);checksum=consume_double(checksum,o->iap[r+steps*j]);checksum=consume_double(checksum,o->sat[r+steps*j]);}
    for(j=0;j<6;j++){checksum=consume_double(checksum,o->u[r+steps*j]);checksum=consume_double(checksum,o->raw[r+steps*j]);}
    checksum=consume_double(checksum,o->energy[r]);
   }
   csim_numeric_sink=checksum;__asm__ __volatile__("" ::: "memory");o->timing[mi]=clock_ms()-begin;
  }
 }
}
static void windows(const Input*a,Output*o){
 uint32_t wi,k;int i;size_t steps=a->n-1;
 for(wi=0;wi<a->nw;wi++){
  uint32_t start=a->starts[wi],mi=start/10;double x[14],xi[6],U[3],frame[14];
  for(i=0;i<14;i++){x[i]=o->x[start+a->n*i];frame[i]=o->y[start+a->n*i];}
  for(i=0;i<3;i++){
   double ed=-frame[4*i+2],eq=o->iap[start+steps*i]-frame[4*i+3],we=a->p[PG_POLES]*frame[4*i+1],ffd=-we*a->p[PG_LQ+i]*frame[4*i+3],ffq=we*(a->p[PG_LD+i]*frame[4*i+2]+a->p[PG_PSI+i]);
   xi[2*i]=((o->raw[start+steps*(2*i)]-a->p[PG_KP_I+i]*ed)-ffd)-(a->dt*a->p[PG_KI_I+i])*ed;
   xi[2*i+1]=((o->raw[start+steps*(2*i+1)]-a->p[PG_KP_I+i]*eq)-ffq)-(a->dt*a->p[PG_KI_I+i])*eq;U[i]=o->z[mi+a->no*(DG_U+i)];
  }
  for(k=0;k<=300;k++){
   uint32_t index=start+k;double b[3],dx[14],tau[3],zero[6]={0};for(i=0;i<3;i++)b[i]=a->bp[index+a->n*i];
   rhs(x,zero,&a->t,b,a->load[index],dx,tau,0,0,0);for(i=0;i<3;i++)o->wtau[k+301*(i+3*wi)]=tau[i];if(k==300)break;
   for(i=0;i<14;i++)frame[i]=x[i]+(o->y[index+a->n*i]-o->x[index+a->n*i]);
   double applied[3],u[6],raw[6],sat[3];for(i=0;i<3;i++)applied[i]=g1_clip(U[i]/(a->p[PG_N+i]*a->p[PG_KT+i]),-a->ct[index+a->n*i],a->ct[index+a->n*i]);
   current_full(frame,applied,a,xi,u,raw,sat);
   if(k==0)for(i=0;i<6;i++)o->wcheck[wi]=fmax(o->wcheck[wi],fabs(u[i]-o->u[start+steps*i]));
   integrate(x,u,&a->t,b,a->load[index],a->dt,a->sub);
  }
 }
}
static void write_output(const char*path,const Input*a,const Output*o){
 FILE*f=fopen(path,"wb");if(!f)exit(89);uint32_t h[4]={a->n,a->no,DG_COUNT,a->nw};fwrite("B10OUT01",1,8,f);fwrite(h,4,4,f);size_t n=a->n,s=n-1,c=a->no;
 const double*ptr[]={o->x,o->tau,o->Te,o->energy,o->y,o->u,o->raw,o->ireq,o->iap,o->sat,o->power,o->z,o->mon,o->delta,o->lo,o->hi,o->timing,o->wtau,o->wcheck,o->narrowlo,o->narrowhi,o->domain};
 size_t sizes[]={14*n,3*n,3*n,n,14*n,6*s,6*s,3*s,3*s,3*s,3*n,DG_COUNT*c,15*c,15*c,15*c,15*c,c,903*(size_t)a->nw,a->nw,15*c,15*c,10*c};int i;
 for(i=0;i<22;i++)if(fwrite(ptr[i],8,sizes[i],f)!=sizes[i])exit(90);if(fclose(f))exit(91);
}
int main(int argc,char**argv){
 if(argc!=3){fprintf(stderr,"input.bin output.bin\n");return 64;}FILE*existing=fopen(argv[2],"rb");if(existing){fclose(existing);fprintf(stderr,"Refuse overwrite\n");return 92;}B10_frequency();double startup=clock_ms();Input a;load_input(argv[1],&a);Output o=allocate_output(&a);printf("B10_READY initialization_ms=%.9f\n",clock_ms()-startup);simulate(&a,&o);windows(&a,&o);write_output(argv[2],&a,&o);printf("B10_QPF_QUERIES=%u\n",B10_frequency_queries);printf("B10_FULL_CLOSED_LOOP_DONE n=%u outer=%u windows=%u\n",a.n,a.no,a.nw);return 0;
}
