#include <math.h>
#include "../native/minimax_peak.h"
__declspec(dllexport) int test_minimax(double*lo,double*hi,double total,double*at,double*model,double scale,double*old,double*out,double*peak){return v6_minimax(lo,hi,total,at,model,scale,old,out,peak);}
