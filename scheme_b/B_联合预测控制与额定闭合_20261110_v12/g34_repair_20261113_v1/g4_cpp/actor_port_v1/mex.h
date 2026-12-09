#ifndef B4_SMALL_ARRAY_API_SHIM_H
#define B4_SMALL_ARRAY_API_SHIM_H
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdarg.h>
#include <setjmp.h>
static jmp_buf g4_actor_jump;
static char g4_actor_error[512];
typedef size_t mwSize;
typedef struct {double*data;size_t n;} mxArray;
#define mxREAL 0
static mxArray b4_arrays[16];static double b4_storage[16][512];static int b4_used;
static void b4_reset(void){b4_used=0;}
static mxArray* mxCreateDoubleMatrix(size_t m,size_t n,int flag){
 (void)flag;if(b4_used>=16||m*n>512){fprintf(stderr,"fixed arena bound\n");exit(71);}int i=b4_used++;
 b4_arrays[i].data=b4_storage[i];b4_arrays[i].n=m*n;memset(b4_storage[i],0,m*n*sizeof(double));return &b4_arrays[i];
}
static double*mxGetPr(const mxArray*a){return a->data;}
static size_t mxGetNumberOfElements(const mxArray*a){return a->n;}
static double mxGetScalar(const mxArray*a){return a->data[0];}
static int mxIsDouble(const mxArray*a){(void)a;return 1;}
static int mxIsComplex(const mxArray*a){(void)a;return 0;}
static int mxIsSparse(const mxArray*a){(void)a;return 0;}
#define mxIsFinite(x) isfinite(x)
static double mxGetNaN(void){return NAN;}
static void mexErrMsgIdAndTxt(const char*id,const char*message,...){va_list args;va_start(args,message);int n=snprintf(g4_actor_error,sizeof(g4_actor_error),"%s: ",id);vsnprintf(g4_actor_error+n,sizeof(g4_actor_error)-n,message,args);va_end(args);longjmp(g4_actor_jump,1);}
static mxArray b4_view(double*data,size_t n){mxArray a={data,n};return a;}
#endif
