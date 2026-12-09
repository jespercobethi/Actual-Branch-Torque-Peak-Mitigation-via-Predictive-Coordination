/* Simulator-only appendage. load_input, current_full, control_full and RK4 stay frozen. */
static void write_gear_trace(const char*path,Input*a) {
 FILE *f=fopen(path,"wbx");if(!f)exit(92);
 static char io_buffer[1024*1024];setvbuf(f,io_buffer,_IOFBF,sizeof(io_buffer));
 uint32_t head[4]={a->n,a->no,a->sub,0};
 if(fwrite("B4GEAR01",1,8,f)!=8||fwrite(head,4,4,f)!=4)exit(90);
 double flags[3]={gear_gap_rad,gear_blade_J,gear_motor_J};
 if(fwrite(flags,8,3,f)!=3)exit(90);
 double x[14],state[512]={0},ms[3]={0},xi[6]={0},iq[3]={0},zero[6]={0};
 double pks[3]={0};size_t ns=0,nms=0;
 double *requests=allocd(3*(size_t)a->no);
 memcpy(x,a->x0,112);
 for(uint32_t k=0;k<a->n;k++){
   double b[3],frame[14],tau[3],dx[14];
   for(int i=0;i<3;i++)b[i]=a->bp[k+a->n*i];
   for(int i=0;i<14;i++)frame[i]=x[i]+a->noise[k+a->n*i];
   rhs(x,zero,&a->t,b,a->load[k],dx,tau,0,0,0);
   for(int i=0;i<3;i++)pks[i]=fmax(pks[i],fabs(tau[i]));
   if(fwrite(x,8,14,f)!=14)exit(90);
   if(k==a->n-1)break;
   if(k%10==0){
     uint32_t mi=k/10;
     double ref[2]={a->ref[k],a->speed[mi]},reported[3],z[DG_COUNT],mon[15],delta[15];
     for(int i=0;i<3;i++)reported[i]=a->cr[k+a->n*i];
     control_full(frame,ref,reported,a,state,&ns,ms,&nms,iq,z,mon,delta);
     int context=(int)z[DG_CONTEXT]-1;if(context<0||context>1)exit(88);
     for(int i=0;i<3;i++)requests[3*mi+i]=iq[i];
   }
   double applied[3],u[6],raw[6],sat[3];
   for(int i=0;i<3;i++)applied[i]=g1_clip(iq[i],-a->ct[k+a->n*i],a->ct[k+a->n*i]);
   current_full(frame,applied,a,xi,u,raw,sat);
   if(fwrite(u,8,6,f)!=6)exit(90);
   integrate(x,u,&a->t,b,a->load[k],a->dt,a->sub);
 }
 size_t m=3*(size_t)a->no;
 if(fwrite(requests,8,m,f)!=m)exit(90);
 free(requests);
 if(fclose(f))exit(91);
 printf("GEAR_STUDY_DONE n=%u sub=%u peaks= %.17g %.17g %.17g\n",a->n,a->sub,pks[0],pks[1],pks[2]);
}
static double parse_study_value(const char*text,double maxval) {
 char *end=NULL;double v=strtod(text,&end);
 if(!end||end==text||*end||!isfinite(v)||v<0||v>maxval)exit(93);
 return v;
}
int main(int argc,char**argv) {
 if(argc!=7){fprintf(stderr,"input.bin output.bin half_gap_rad blade_delta_J motor_delta_J substep_factor\n");return 64;}
 gear_gap_rad=parse_study_value(argv[3],.001);
 gear_blade_J=parse_study_value(argv[4],4500.);
 gear_motor_J=parse_study_value(argv[5],.001);
 double factor=parse_study_value(argv[6],2.);
 if(factor!=1.&&factor!=2.)return 93;
 Input a;load_input(argv[1],&a);
 if(a.n!=60001||a.no!=6000||a.sub*factor>16.)return 83;
 for(int i=0;i<3;i++){
   if(a.t.N[i]!=600.)return 83;
   a.t.J[i]+=gear_motor_J;
 }
 a.t.Jb+=gear_blade_J;
 a.sub=(uint32_t)(a.sub*factor);
 write_gear_trace(argv[2],&a);
 return 0;
}
