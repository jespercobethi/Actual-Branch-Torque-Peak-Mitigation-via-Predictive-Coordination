#include <math.h>
#include "../native/share_fraction.h"
__declspec(dllexport) double test_share(double*r,double*dr,int n,double allowance,double maximum){return v7_share_fraction(r,dr,n,allowance,maximum);}
