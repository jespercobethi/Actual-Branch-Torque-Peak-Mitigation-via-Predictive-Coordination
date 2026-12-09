/* New signed loss surface; positive and negative rotating data stay separate.
   Included by the versioned dissipative backend before its unchanged plant/run code. */
struct LossGrid { int n[4], negative; double ax[4][64], reg; double *value; };
struct LossPlant { Plant base; const LossGrid *loss[3]; };

static size_t signed_offset(const LossGrid *g, int T, int id, int iq, int rpm) {
 return 3*((((size_t)T*g->n[1]+id)*g->n[2]+iq)*g->n[3]+rpm);
}
static void signed_low(const double *p0,const double *p1,double w0,double w1,double w,double *out){
 double b0=(p1[1]/w1-p0[1]/w0)/(w1-w0), b1=(p1[2]/w1-p0[2]/w0)/(w1-w0);
 out[0]=p0[0]*(w/w0)*(w/w0);
 out[1]=w*((p0[1]/w0-b0*w0)+b0*w);
 out[2]=w*((p0[2]/w0-b1*w0)+b1*w);
}
extern "C" G4_API void *g4_loss_create(const int32_t*, const double*, const double*){
 error("SIGNED_LOSS_BACKEND_REQUIRES_EXPLICIT_SIGNED_FACTORY");return NULL;
}
extern "C" G4_API void *g4_loss_create_signed(const int32_t *n, const double *ax, const double *P, double regularization_rad_s){
 error_text[0]=0;
 if(!n||!ax||!P||!isfinite(regularization_rad_s)||regularization_rad_s<=0){error("INVALID_SIGNED_LOSS_GRID_INPUT");return NULL;}
 size_t count=3;
 for(int j=0;j<4;j++){
  if(n[j]<2||n[j]>64){error("SIGNED_LOSS_AXES_NEED_TWO_OR_MORE_SAMPLES");return NULL;}
  count*=n[j];if(count>4194304){error("LOSS_GRID_TOO_LARGE");return NULL;}
 }
 if(!finite_array(P,(int)count)){error("NONFINITE_LOSS_GRID");return NULL;}
 for(size_t i=0;i<count;i++)if(P[i]<0){error("NONPASSIVE_NEGATIVE_LOSS");return NULL;}
 LossGrid *g=(LossGrid*)calloc(1,sizeof(LossGrid));if(!g){error("ALLOCATION_FAILURE");return NULL;}
 g->reg=regularization_rad_s;
 int k=0;
 for(int j=0;j<4;j++){
  g->n[j]=n[j];
  for(int i=0;i<n[j];i++){
   double v=ax[k++];
   if(!isfinite(v)||(i&&v<=g->ax[j][i-1])){free(g);error("ORDERED_FINITE_LOSS_AXES_REQUIRED");return NULL;}
   g->ax[j][i]=v;
  }
 }
 while(g->negative<n[3]&&g->ax[3][g->negative]<0)g->negative++;
 int nc=g->negative;
 if(nc<2||n[3]-nc<2||-g->ax[3][nc-1]<=g->reg||g->ax[3][nc]<=g->reg){
  free(g);error("NEED_TWO_NONZERO_SPEED_LEVELS_PER_DIRECTION_ABOVE_REGULARIZATION");return NULL;
 }
 for(int it=0;it<n[0];it++)for(int i=0;i<n[1];i++)for(int q=0;q<n[2];q++)for(int s=0;s<2;s++){
  int i0=s?nc:nc-1,i1=s?nc+1:nc-2;
  double w0=fabs(g->ax[3][i0]),w1=fabs(g->ax[3][i1]);
  const double *p0=P+signed_offset(g,it,i,q,i0),*p1=P+signed_offset(g,it,i,q,i1);
  for(int j=1;j<3;j++){
   double b=(p1[j]/w1-p0[j]/w0)/(w1-w0),a=p0[j]/w0-b*w0;
   if(!isfinite(a)||!isfinite(b)||a<0||b<0){free(g);error("SIGNED_LOW_SPEED_CORE_REQUIRES_NONNEGATIVE_UNCLIPPED_COEFFICIENTS");return NULL;}
  }
 }
 g->value=(double*)malloc(count*sizeof(double));
 if(!g->value){free(g);error("ALLOCATION_FAILURE");return NULL;}
 memcpy(g->value,P,count*sizeof(double));return g;
}
extern "C" G4_API void g4_loss_destroy(void *p){if(p){LossGrid*g=(LossGrid*)p;free(g->value);free(g);}}

static int loss_eval(const LossGrid *g,const double *x,double *out){
 if(!g||!finite_array(x,4))return error("NONFINITE_LOSS_STATE");
 int nc=g->negative, lo[3];double f[3],w=fabs(x[3]);
 for(int j=0;j<4;j++){
  if(x[j]<g->ax[j][0]||x[j]>g->ax[j][g->n[j]-1]){
   snprintf(error_text,sizeof(error_text),"SIGNED_LOSS_DOMAIN_AXIS_%d: %.17g not in [%.17g,%.17g]",j,x[j],g->ax[j][0],g->ax[j][g->n[j]-1]);return 1;
  }
  if(j==3)break;
  int k=0;while(k<g->n[j]-2&&x[j]>=g->ax[j][k+1])k++;
  lo[j]=k;f[j]=(x[j]-g->ax[j][k])/(g->ax[j][k+1]-g->ax[j][k]);
 }
 out[0]=out[1]=out[2]=out[3]=0;
 if(w==0)return 0;
 int positive=x[3]>0, i0=positive?nc:nc-1, i1=positive?nc+1:nc-2;
 double w0=fabs(g->ax[3][i0]),w1=fabs(g->ax[3][i1]);
 int speed=positive?nc:0;double f_speed=0;
 if(w>=w0){
  int last=positive?g->n[3]-1:nc-1;
  while(speed<last-1&&x[3]>=g->ax[3][speed+1])speed++;
  f_speed=(x[3]-g->ax[3][speed])/(g->ax[3][speed+1]-g->ax[3][speed]);
 }
 for(int mask=0;mask<8;mask++){
  int j[3];double weight=1;
  for(int k=0;k<3;k++){
   bool hi=(mask>>k)&1;j[k]=lo[k]+hi;weight*=hi?f[k]:1-f[k];
  }
  if(weight==0)continue;
  double v[3];
  if(w>=w0){
   const double *p=g->value+signed_offset(g,j[0],j[1],j[2],speed);
   for(int k=0;k<3;k++)v[k]=(1-f_speed)*p[k]+f_speed*p[k+3];
  }else{
   const auto pt=[&](int i){return g->value+signed_offset(g,j[0],j[1],j[2],i);};
   signed_low(pt(i0),pt(i1),w0,w1,w,v);
   if(w<g->reg){
    // A common quadratic centre gives equal one-sided drag derivatives at zero speed.
    double a[3],b[3],u=w/g->reg,h=u*u*(3-2*u);
    signed_low(pt(nc-1),pt(nc-2),-g->ax[3][nc-1],-g->ax[3][nc-2],g->reg,a);
    signed_low(pt(nc),pt(nc+1),g->ax[3][nc],g->ax[3][nc+1],g->reg,b);
    for(int k=0;k<3;k++)v[k]=(1-h)*(a[k]<b[k]?a[k]:b[k])*u*u+h*v[k];
   }
  }
  for(int k=0;k<3;k++)out[k]+=weight*v[k];
 }
 out[3]=(out[0]+out[1]+out[2])/x[3];
 return finite_array(out,4)?0:error("NONFINITE_LOSS_RESULT");
}
extern "C" G4_API int g4_loss_evaluate(const void *g,const double *x,double *out){
 error_text[0]=0;return loss_eval((const LossGrid*)g,x,out);
}
