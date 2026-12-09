"""Port original window policy and risk actor to explicit nominal-map hooks.

Only owned copies are changed. Original sources/flags/hashes remain recorded.
No previous interval calibration is carried into the new motor model.
"""
from g4_cpp_common import *
import re
import subprocess
import time


def build_actor(tag):
    guard();folder=HERE/'actor_port_v1';folder.mkdir(exist_ok=False)
    snapshot=HERE/'legacy_snapshot_v1'
    source=snapshot/'native/v37_controller.c'
    original=source.read_text(encoding='utf-8')
    for name in ['recovery_layout.h','handoff_layout.h','qp_core.h','minimax_peak.h','share_fraction.h']:
        (folder/name).write_bytes((snapshot/'native'/name).read_bytes())
    shim=(snapshot/'runtime/mex.h').read_text(encoding='utf-8')
    shim=shim.replace('#include <stdarg.h>','#include <stdarg.h>\n#include <setjmp.h>\nstatic jmp_buf g4_actor_jump;\nstatic char g4_actor_error[512];')
    pattern=r'static void mexErrMsgIdAndTxt\(const char\*id,const char\*message,\.\.\.\)\{[^\n]+\}'
    replacement='static void mexErrMsgIdAndTxt(const char*id,const char*message,...){va_list args;va_start(args,message);int n=snprintf(g4_actor_error,sizeof(g4_actor_error),"%s: ",id);vsnprintf(g4_actor_error+n,sizeof(g4_actor_error)-n,message,args);va_end(args);longjmp(g4_actor_jump,1);}'
    shim,count=re.subn(pattern,lambda _:replacement,shim)
    if count!=1:raise ValueError('EXACT_SHIM_ERROR_HOOK_NOT_FOUND')
    (folder/'mex.h').write_text(shim,encoding='utf-8')
    prefix='''#include "mex.h"
typedef int (*G4Prediction)(const double*,double,double*,double*,void*);
static G4Prediction g4_prediction_hook;static void*g4_prediction_context;
static double g4_nominal_torque[3],g4_nominal_cap[3];
#define mexFunction g4_actor_gateway
'''
    old='static void prediction(const double*model,const double*x,double M,double*at,double*av){'
    start=original.index(old);end=original.index('static void allocate(',start)
    text=original[:start]+'''static void prediction(const double*model,const double*x,double M,double*at,double*av){
 (void)model;if(!g4_prediction_hook||g4_prediction_hook(x,M,at,av,g4_prediction_context))mexErrMsgIdAndTxt("g4:NominalPrediction","Nominal cache/map hook failed");
}
'''+original[end:]
    old_ua='Ua[i]=p[PG_N+i]*1.5*p[PG_POLES]*(p[PG_PSI+i]*y[9+i]+(p[PG_LD+i]-p[PG_LQ+i])*y[6+i]*y[9+i]);'
    old_cap='cap[i]=reported[i]*p[PG_N+i]*p[PG_KT+i];'
    if text.count(old_ua)!=1 or text.count(old_cap)!=1:raise ValueError('EXACT_NOMINAL_HOOK_NOT_FOUND')
    text=text.replace(old_ua,'Ua[i]=g4_nominal_torque[i];').replace(old_cap,'cap[i]=g4_nominal_cap[i];')
    suffix='''
#undef mexFunction
__declspec(dllexport) const char*g4_actor_last_error(void){return g4_actor_error;}
__declspec(dllexport) int g4_actor_step(const double*y,const double*ref,const double*received,const double*p,const double*model,const double*old,int oldn,const double*torque,const double*cap,G4Prediction hook,void*context,double*iq,double*next,int*nextn,double*diagnostic){
 if(oldn<0||oldn>512||!hook)return 2;g4_actor_error[0]=0;
 if(setjmp(g4_actor_jump))return 1;
 memcpy(g4_nominal_torque,torque,24);memcpy(g4_nominal_cap,cap,24);g4_prediction_hook=hook;g4_prediction_context=context;
 mxArray args[6],*result[3];const mxArray*in[6];
 args[0]=b4_view((double*)y,14);args[1]=b4_view((double*)ref,2);args[2]=b4_view((double*)received,3);
 args[3]=b4_view((double*)p,PG_COUNT);args[4]=b4_view((double*)model,450);args[5]=b4_view((double*)old,oldn);
 for(int j=0;j<6;j++)in[j]=args+j;b4_reset();g4_actor_gateway(3,result,6,in);
 if(result[1]->n>512)return 3;memcpy(iq,result[0]->data,24);*nextn=(int)result[1]->n;memcpy(next,result[1]->data,8*result[1]->n);memcpy(diagnostic,result[2]->data,8*DG_COUNT);return 0;
}
'''
    generated=folder/'g4_nominal_actor.c';generated.write_text(prefix+text+suffix,encoding='utf-8')
    protocol=read(ROOT/'config/g1_v37_validation_protocol.json')
    baseline=[s for s in protocol['baseline']['command'] if s.startswith('-D')]
    profiles={'policy0_window':baseline+['-DV36_LOOKAHEAD_S=0','-DV37_RISK_EXTRA=0'],
              'risk_s45_e1000_a10':protocol['build']['flags']}
    compiler=Path('E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe')
    directory=WORK/'build'/tag;directory.mkdir(parents=True,exist_ok=False)
    results=[]
    for name,flags in profiles.items():
        dll=directory/(name+'.dll')
        command=[str(compiler),'cc','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math',
                 '-ffp-contract=off',*flags,'-I',str(folder),str(generated),'-o',str(dll)]
        start=time.monotonic();process=subprocess.run(command,capture_output=True,timeout=600,env=dict(os.environ),cwd=directory)
        log=directory/(name+'_compile.log');log.write_bytes(process.stdout+process.stderr)
        result=dict(policy=name,command=command,actual_exit_code=process.returncode,elapsed_s=time.monotonic()-start,
                    dll=str(dll),sha256=sha(dll) if dll.exists() else None,log=str(log),log_sha256=sha(log))
        results.append(result)
        print('ACTOR_COMPILE',name,process.returncode,flush=True)
        if process.returncode:break
    receipt=dict(utc=utc(),status='NOMINAL_MAP_HOOKED_ORIGINAL_ACTOR_PORTS',profiles=results,
        source_original=str(source),source_original_sha256=sha(source),generated=str(generated),generated_sha256=sha(generated),
        exact_changes=['prediction hook uses new 20-state nominal cache','nominal measured torque uses full coenergy map',
                       'nominal symmetric torque capability uses current received Iq limits and full coenergy map',
                       'returned legacy linear iq conversion discarded; caller solves nominal nonlinear inverse torque',
                       'DLL errors return through setjmp rather than terminating caller'],
        original_allocation_observer_governor_logic_preserved=True,old_450_cache_reused=False,
        old_G1_G2_modified=False,environment={key:os.environ.get(key) for key in
             ['TEMP','TMP','PYTHONPYCACHEPREFIX','XDG_CACHE_HOME','MPLCONFIGDIR','NUMBA_CACHE_DIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']},
        files=[dict(path=str(p),sha256=sha(p)) for p in folder.iterdir() if p.is_file()],
        formal_G4_tasks=0,G4_pass=False)
    path=EVIDENCE/(tag+'_actor_compile_receipt.json');write_new(path,receipt);guard()
    if len(results)!=2 or any(r['actual_exit_code'] for r in results):raise RuntimeError('ACTOR_COMPILE_FAILURE: '+str(path))
    return receipt,path


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);a=p.parse_args()
    result,path=build_actor(a.tag)
    print('ACTOR_PORTS_READY',path,flush=True)
