#include "../native/qp5_feasible.h"
__declspec(dllexport) int test_qp5(double*H,double*g,double*A,double*b,int nc,double*x0,double*x,double*dual,int*iters,int*active,double*primal,double*stationarity){return q5_solve(H,g,A,b,nc,x0,x,dual,iters,active,primal,stationarity);}
