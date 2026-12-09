#ifndef V7_SHARE_FRACTION_H
#define V7_SHARE_FRACTION_H
/* Largest feasible interpolation fraction in a convex quadratic sublevel. */
static double v7_share_fraction(const double*r,const double*dr,int n,double relative_allowance,double maximum){
 double A=0,B=0,C=0;int i;
 for(i=0;i<n;i++){A+=dr[i]*dr[i];B+=2*r[i]*dr[i];C+=r[i]*r[i];}
 if(A<1e-30)return maximum;
 double extra=((1+relative_allowance)*(1+relative_allowance)-1)*C;
 double disc=sqrt(fmax(0,B*B+4*A*extra));
 double limit=B>0?(B+disc>0?2*extra/(B+disc):0):(-B+disc)/(2*A);
 return fmax(0,fmin(maximum,limit));
}
#endif
