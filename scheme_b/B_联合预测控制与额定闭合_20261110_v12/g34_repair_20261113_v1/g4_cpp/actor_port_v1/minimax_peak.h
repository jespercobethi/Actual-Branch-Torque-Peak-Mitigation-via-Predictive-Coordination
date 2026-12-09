#ifndef V6_MINIMAX_PEAK_H
#define V6_MINIMAX_PEAK_H
/* Three fixed-total inputs reduce to a 2D convex polygon. Every one of the
   15 absolute torque constraints is retained, without an active-node guess. */
typedef struct {double x,y;} V6Point;
static int v6_clip(V6Point *v,int n,double a,double b,double c){
 V6Point tmp[64];int i,m=0;
 for(i=0;i<n;i++){
  V6Point p=v[i],q=v[(i+1)%n];double fp=a*p.x+b*p.y-c,fq=a*q.x+b*q.y-c;
  int ip=fp<=1e-12,iq=fq<=1e-12;
  if(ip){if(m>=63)return -1;tmp[m++]=p;}
  if(ip!=iq){double f=fp/(fp-fq);if(m>=63)return -1;tmp[m++]=(V6Point){p.x+f*(q.x-p.x),p.y+f*(q.y-p.y)};}
 }
 for(i=0;i<m;i++)v[i]=tmp[i];return m;
}
static int v6_polygon(const double*lo,const double*hi,double total,const double*at,const double*model,double scale,double peak,V6Point*v){
 int n=4,j,i,sg;double t=total/scale;
 v[0]=(V6Point){lo[0]/scale,lo[1]/scale};v[1]=(V6Point){hi[0]/scale,lo[1]/scale};
 v[2]=(V6Point){hi[0]/scale,hi[1]/scale};v[3]=(V6Point){lo[0]/scale,hi[1]/scale};
 n=v6_clip(v,n,1,1,t-lo[2]/scale);if(n<=0)return n;
 n=v6_clip(v,n,-1,-1,hi[2]/scale-t);if(n<=0)return n;
 for(j=0;j<5;j++)for(i=0;i<3;i++){
  const double*B=model+360+9*j;double a=B[i]-B[i+6],b=B[i+3]-B[i+6],f=at[3*j+i]+B[i+6]*total;
  for(sg=-1;sg<=1;sg+=2){n=v6_clip(v,n,sg*a,sg*b,(peak-sg*f)/scale);if(n<=0)return n;}
 }
 return n;
}
static double v6_predicted_peak(const double*at,const double*model,const double*u){
 int j,i,k;double maximum=0;
 for(j=0;j<5;j++)for(i=0;i<3;i++){double y=at[3*j+i];for(k=0;k<3;k++)y+=model[360+9*j+i+3*k]*u[k];maximum=fmax(maximum,fabs(y));}return maximum;
}
static int v6_minimax(const double*lo,const double*hi,double total,const double*at,const double*model,double scale,const double*previous,double*out,double*optimal_peak){
 V6Point poly[64];double l=0,h=v6_predicted_peak(at,model,previous),old[3],best=1e300;int it,n,i;
 for(i=0;i<3;i++)old[i]=previous[i]/scale;
 for(it=0;it<22;it++){double m=.5*(l+h);n=v6_polygon(lo,hi,total,at,model,scale,m,poly);if(n>0)h=m;else if(n==0)l=m;else return 0;}
 n=v6_polygon(lo,hi,total,at,model,scale,h+.005,poly);if(n<=0)return 0;
 for(i=0;i<n;i++){
  V6Point p=poly[i],q=poly[(i+1)%n];double dx=q.x-p.x,dy=q.y-p.y,dz=-dx-dy;
  double ex=p.x-old[0],ey=p.y-old[1],ez=total/scale-p.x-p.y-old[2];
  double denom=dx*dx+dy*dy+dz*dz,f=denom>0?-(ex*dx+ey*dy+ez*dz)/denom:0;
  f=fmax(0,fmin(1,f));double x=p.x+f*dx,y=p.y+f*dy,z=total/scale-x-y,d=(x-old[0])*(x-old[0])+(y-old[1])*(y-old[1])+(z-old[2])*(z-old[2]);
  if(d<best){best=d;out[0]=x*scale;out[1]=y*scale;out[2]=total-out[0]-out[1];}
 }
 *optimal_peak=h;return 1;
}
#endif
