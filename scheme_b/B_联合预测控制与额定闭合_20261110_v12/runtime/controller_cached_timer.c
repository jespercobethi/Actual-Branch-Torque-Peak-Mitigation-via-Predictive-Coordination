#include "mex.h"
#include <windows.h>
/*Serial executable runtime. QPF is constant throughout a system boot.*/
static LARGE_INTEGER B10_frequency_value;
static unsigned B10_frequency_queries;
static double B10_frequency(void){
 if(B10_frequency_value.QuadPart==0){if(!QueryPerformanceFrequency(&B10_frequency_value)||B10_frequency_value.QuadPart<=0)exit(95);B10_frequency_queries++;}
 return (double)B10_frequency_value.QuadPart;
}

#define mexFunction __attribute__((noinline)) b4_actor_gateway
#include "../native/handoff_cached_timer.c"
#undef mexFunction
#define mexFunction __attribute__((noinline)) b4_current_gateway
#include "../native/handoff_current_mex.c"
#undef mexFunction
#define mexFunction __attribute__((noinline)) b4_monitor_gateway
#include "../native/monitor_mex.c"
#undef mexFunction
typedef struct {uint32_t count;double start,duration,amplitude,bus,dt;double *frames,*reported,*capacity,*time,*expected_iq,*expected_actor,*expected_monitor,*expected_voltage;} B4Case;
static void read_exact(FILE*f,void*p,size_t size){if(fread(p,1,size,f)!=size){fprintf(stderr,"fixture truncated\n");exit(73);}}
static double*read_doubles(FILE*f,size_t n){double*p=malloc(n*sizeof(double));if(!p)exit(74);read_exact(f,p,n*sizeof(double));return p;}
static double clock_ms(void){LARGE_INTEGER c;QueryPerformanceCounter(&c);return 1000.*c.QuadPart/B10_frequency();}
static void reference(double t,const B4Case*c,double*r){double v=(t-c->start)/c->duration,q=fmax(0,fmin(1,v));r[0]=c->amplitude*(10*pow(q,3)-15*pow(q,4)+6*pow(q,5));r[1]=(v<=0||v>=1)?0:c->amplitude/c->duration*(30*pow(q,2)-60*pow(q,3)+30*pow(q,4));}
/* Public numeric update: current sensor/reference/reported capacity only. */
__declspec(dllexport) void b4_control_update(double*raw,double*ref,double*reported,double*p,double*model,double*state,size_t*state_n,double*ms,size_t*ms_n,double*iq,double*packet,double*monitor){
 const int order[14]={0,4,8,1,5,9,2,6,10,3,7,11,12,13};double grouped[14],weight=1;mxArray a[8],*out[4];const mxArray*in[8];int i;
 for(i=0;i<14;i++)grouped[i]=raw[order[i]];
 a[0]=b4_view(grouped,14);a[1]=b4_view(ref,2);a[2]=b4_view(reported,3);a[3]=b4_view(p,PG_COUNT);a[4]=b4_view(model,450);a[5]=b4_view(state,*state_n);for(i=0;i<6;i++)in[i]=&a[i];
 b4_reset();b4_actor_gateway(3,out,6,in);memcpy(iq,out[0]->data,3*sizeof(double));*state_n=out[1]->n;memcpy(state,out[1]->data,*state_n*sizeof(double));memcpy(packet,out[2]->data,DG_COUNT*sizeof(double));
 a[0]=b4_view(raw,14);a[1]=b4_view(packet+DG_TAUHAT,3);a[2]=b4_view(packet+DG_PREDICTOR_LOAD,1);a[3]=b4_view(packet+DG_U,3);a[4]=b4_view(p,PG_COUNT);a[5]=b4_view(model,450);a[6]=b4_view(ms,*ms_n);a[7]=b4_view(&weight,1);for(i=0;i<8;i++)in[i]=&a[i];
 b4_reset();b4_monitor_gateway(3,out,8,in);memcpy(monitor,out[0]->data,15*sizeof(double));*ms_n=3;memcpy(ms,out[1]->data,3*sizeof(double));
}
__declspec(dllexport) void b4_current_update(double*raw,double*reference_iq,double*p,double*integral,double dt,double bus,double*voltage){
 mxArray a[5],*out[4];const mxArray*in[5];int i;a[0]=b4_view(raw,14);a[1]=b4_view(reference_iq,3);a[2]=b4_view(p,PG_COUNT);a[3]=b4_view(integral,6);a[4]=b4_view(&dt,1);for(i=0;i<5;i++)in[i]=&a[i];
 b4_reset();b4_current_gateway(4,out,5,in);memcpy(voltage,out[0]->data,6*sizeof(double));memcpy(integral,out[1]->data,6*sizeof(double));
 for(i=0;i<3;i++){double d=voltage[2*i],q=voltage[2*i+1],factor=fmin(1,(bus/sqrt(3))/fmax(hypot(d,q),2.2204460492503131e-16));voltage[2*i]*=factor;voltage[2*i+1]*=factor;integral[2*i]+=dt*p[PG_KAW_I]*(voltage[2*i]-d);integral[2*i+1]+=dt*p[PG_KAW_I]*(voltage[2*i+1]-q);}
}
#ifdef B4_RUNTIME_MAIN
static volatile uint64_t b4_numeric_output_sink;
int main(int argc,char**argv){
 if(argc!=4){fprintf(stderr,"fixture timing_csv receipt_json\n");return 64;}FILE*f=fopen(argv[1],"rb");if(!f)return 65;char magic[8];uint32_t header[3];read_exact(f,magic,8);read_exact(f,header,12);
 if(memcmp(magic,"B4RTV001",8)||header[0]!=PG_COUNT||header[1]!=450||header[2]!=2)return 66;
 double*p=read_doubles(f,PG_COUNT),*model=read_doubles(f,450);B4Case cases[2];int c,k,n,i,trial;size_t total=0;
 for(c=0;c<2;c++){B4Case*q=&cases[c];read_exact(f,&q->count,4);double info[5];read_exact(f,info,sizeof(info));q->start=info[0];q->duration=info[1];q->amplitude=info[2];q->bus=info[3];q->dt=info[4];size_t inner=10*q->count;
  q->frames=read_doubles(f,inner*14);q->reported=read_doubles(f,q->count*3);q->capacity=read_doubles(f,inner*3);q->time=read_doubles(f,q->count);q->expected_iq=read_doubles(f,q->count*3);q->expected_actor=read_doubles(f,q->count*15);q->expected_monitor=read_doubles(f,q->count*15);q->expected_voltage=read_doubles(f,inner*6);total+=q->count;
 }fclose(f);if(total!=10000)return 67;double*timings=calloc(4*total,sizeof(double));double e_iq=0,e_actor=0,e_monitor=0,e_voltage=0;
 for(trial=0;trial<4;trial++){size_t offset=trial*total;
  for(c=0;c<2;c++){B4Case*q=&cases[c];double state[512]={0},ms[3]={0},integral[6]={0};size_t ns=0,nms=0;
   for(k=0;k<(int)q->count;k++){
    double begin=clock_ms(),raw[14],ref[2],reported[3],iq[3],packet[DG_COUNT],mon[15],voltage[60];memcpy(raw,q->frames+140*k,sizeof(raw));reference(q->time[k],q,ref);memcpy(reported,q->reported+3*k,sizeof(reported));
    b4_control_update(raw,ref,reported,p,model,state,&ns,ms,&nms,iq,packet,mon);
    for(n=0;n<10;n++){double applied[3];size_t ix=10*k+n;memcpy(raw,q->frames+14*ix,sizeof(raw));for(i=0;i<3;i++)applied[i]=fmax(-q->capacity[3*ix+i],fmin(q->capacity[3*ix+i],iq[i]));b4_current_update(raw,applied,p,integral,q->dt,q->bus,voltage+6*n);}
    __asm__ __volatile__("" ::: "memory");timings[offset+k]=clock_ms()-begin;
    /* Test-only consumption occurs AFTER the timer; all computed numerical
       outputs remain observable in every trial, preventing dead-code removal. */
    uint64_t checksum=1469598103934665603ULL,bits;
    for(i=0;i<DG_COUNT;i++){memcpy(&bits,packet+i,sizeof(bits));checksum=(checksum^bits)*1099511628211ULL;}
    for(i=0;i<15;i++){memcpy(&bits,mon+i,sizeof(bits));checksum=(checksum^bits)*1099511628211ULL;}
    for(i=0;i<60;i++){memcpy(&bits,voltage+i,sizeof(bits));checksum=(checksum^bits)*1099511628211ULL;}
    b4_numeric_output_sink=checksum;
    if(trial==1){for(i=0;i<3;i++)e_iq=fmax(e_iq,fabs(iq[i]-q->expected_iq[3*k+i]));for(i=0;i<15;i++){e_actor=fmax(e_actor,fabs(packet[DG_PREDICTIONS+i]-q->expected_actor[15*k+i]));e_monitor=fmax(e_monitor,fabs(mon[i]-q->expected_monitor[15*k+i]));}for(n=0;n<10;n++)for(i=0;i<6;i++)e_voltage=fmax(e_voltage,fabs(voltage[6*n+i]-q->expected_voltage[6*(10*k+n)+i]));}
   }offset+=q->count;
  }
 }
 f=fopen(argv[2],"w");if(!f)return 68;fprintf(f,"trial,period,serial_stack_ms\n");for(trial=0;trial<4;trial++)for(k=0;k<(int)total;k++)fprintf(f,"%d,%d,%.10g\n",trial,k+1,timings[trial*total+k]);fclose(f);
 int equivalent=e_iq<=1e-6&&e_actor<=1e-3&&e_monitor<=1e-3&&e_voltage<=1e-7;
 f=fopen(argv[3],"w");if(!f)return 69;fprintf(f,"{\"status\":\"STANDALONE_FROZEN_EQUATION_REPLAY_COMPLETE\",\"equivalence_pass\":%s,\"outer_replay_updates\":10000,\"current_replay_updates\":100000,\"maximum_iq_difference_A\":%.17g,\"maximum_actor_prediction_difference_Nm\":%.17g,\"maximum_monitor_prediction_difference_Nm\":%.17g,\"maximum_physical_voltage_difference_V\":%.17g,\"measured_updates\":30000,\"warmup_updates\":10000,\"all_first_periods_included\":true,\"MATLAB_pipeline_relabelled\":false,\"hardware_WCET_certified\":false}\n",equivalent?"true":"false",e_iq,e_actor,e_monitor,e_voltage);fclose(f);return equivalent?0:3;
}
#endif
