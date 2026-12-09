/* Numerical interface probe only; NOT an accepted full motor/closed-loop model.
   Full 2x2 incremental flux Jacobian; amplitude-invariant dq convention. */
#include <stdio.h>
#include <stdlib.h>
#include <math.h>

int main(int argc, char **argv) {
    double x[14], z[4];
    if (argc != 15) return 64;
    for (int i=0; i<14; ++i) {
        char *end;
        x[i] = strtod(argv[i+1], &end);
        if (*end || !isfinite(x[i])) return 65;
    }
    /* Rs, pairs, lambda_d,lambda_q,Ldd,Ldq,Lqd,Lqq,id,iq,vd,vq,omega,probe_tag */
    double Rs=x[0],p=x[1],ld=x[2],lq=x[3],a=x[4],b=x[5],c=x[6],d=x[7];
    double id=x[8],iq=x[9],vd=x[10],vq=x[11],w=x[12],det=a*d-b*c;
    if (Rs<=0 || p<=0 || a<=0 || d<=0 || det<=0 || x[13]!=1) return 66;
    double rd=vd-Rs*id+p*w*lq,rq=vq-Rs*iq-p*w*ld;
    z[0]=(d*rd-b*rq)/det;z[1]=(-c*rd+a*rq)/det;
    z[2]=1.5*p*(ld*iq-lq*id);z[3]=1.5*Rs*(id*id+iq*iq);
    for(int i=0;i<4;++i) if(!isfinite(z[i])) return 67;
    printf("{\"did_A_s\":%.17g,\"diq_A_s\":%.17g,\"flux_torque_Nm\":%.17g,\"copper_W\":%.17g}\n",z[0],z[1],z[2],z[3]);
    return 0;
}
