"""Generate a versioned cached-basis kernel and native nominal hot path."""
from g4_cpp_common import *
import argparse,subprocess,time


def generate():
    old=HERE/'g4_backend.cpp';text=old.read_text(encoding='utf-8')
    before='struct Map {int32_t nt,np;int32_t terms[256][4];double c[16][256],temp[16],p[17];};'
    after='struct Map {int32_t nt,np,nh;int32_t terms[256][4],harmonics[256],harmonic_index[256];double c[16][256],temp[16],p[17];};'
    if text.count(before)!=1:raise ValueError('MAP_STRUCT_MATCH_FAILED')
    text=text.replace(before,after)
    before='for(int k=0;k<np;k++)memcpy(m->c[k],c+nt*k,nt*sizeof(double));return m;'
    after='''for(int j=0;j<nt;j++){int h=terms[4*j+2],k=0;while(k<m->nh&&m->harmonics[k]!=h)k++;if(k==m->nh)m->harmonics[m->nh++]=h;m->harmonic_index[j]=k;}
 for(int k=0;k<np;k++)memcpy(m->c[k],c+nt*k,nt*sizeof(double));return m;'''
    if text.count(before)!=1:raise ValueError('MODEL_PRECOMPUTE_MATCH_FAILED')
    text=text.replace(before,after)
    start=text.index(' for(int j=0;j<m->nt;j++){',text.index('static int field('));end=text.index('\n double minimum=',start)
    optimized=''' double pd[13],pq[13],hc[256],hs[256],sd=m->p[2],sq=m->p[3];pd[0]=pq[0]=1;
 double xd=(x[0]-m->p[0])/sd,xq=(x[1]-m->p[1])/sq;
 for(int j=1;j<13;j++){pd[j]=pd[j-1]*xd;pq[j]=pq[j-1]*xq;}
 for(int j=0;j<m->nh;j++){double h=m->harmonics[j];hc[j]=h?cos(h*x[2]):1;hs[j]=h?sin(h*x[2]):0;}
 for(int j=0;j<m->nt;j++){
  slope=m->np==1?0:(m->c[k+1][j]-m->c[k][j])/(m->temp[k+1]-m->temp[k]);coef=m->c[k][j]+(T-m->temp[k])*slope;
  int a=m->terms[j][0],b=m->terms[j][1],h=m->terms[j][2],kind=m->terms[j][3],ix=m->harmonic_index[j];
  double angular=kind?hs[ix]:hc[ix],angular_d=h*(kind?hc[ix]:-hs[ix]);
  double polynomial=pd[a]*pq[b],dd=a?((double)a*pd[a-1]*pq[b]/sd):0,qq=b?((double)b*pd[a]*pq[b-1]/sq):0;
  double ddd=a>=2?((double)a*(a-1)*pd[a-2]*pq[b]/(sd*sd)):0;
  double qqq=b>=2?((double)b*(b-1)*pd[a]*pq[b-2]/(sq*sq)):0;
  double ddq=a&&b?((double)a*b*pd[a-1]*pq[b-1]/(sd*sq)):0;
  out[0]+=polynomial*angular*coef;out[1]+=dd*angular*coef;out[2]+=qq*angular*coef;
  out[3]+=ddd*angular*coef;out[4]+=ddq*angular*coef;out[5]+=qqq*angular*coef;
  out[6]+=polynomial*angular_d*coef;out[7]+=dd*angular_d*coef;out[8]+=qq*angular_d*coef;
  out[9]+=polynomial*angular*slope;out[10]+=dd*angular*slope;out[11]+=qq*angular*slope;
 }'''
    text=text[:start]+optimized+text[end:]
    files=[('g4_backend_fast_v1.cpp',text),
        ('g4_dissipative_fast_v1.cpp',(HERE/'g4_dissipative_backend.cpp').read_text().replace('#include "g4_backend.cpp"','#include "g4_backend_fast_v1.cpp"')),
        ('g4_regression_fast_v1.cpp',(HERE/'g4_regression_backend.cpp').read_text().replace('#include "g4_dissipative_backend.cpp"','#include "g4_dissipative_fast_v1.cpp"'))]
    records=[]
    for name,body in files:
        target=HERE/name
        if target.exists():raise FileExistsError(target)
        target.write_text(body,encoding='utf-8');records.append(dict(path=str(target),sha256=sha(target)))
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--tag',required=True);a=p.parse_args();guard();files=generate()
    folder=WORK/'build'/a.tag;folder.mkdir(parents=True,exist_ok=False);dll=folder/'g4_fast_backend.dll'
    compiler=Path('E:/B_G1_toolchain_20261108_v2/zig-windows-x86_64-0.13.0/zig.exe')
    cmd=[str(compiler),'c++','-std=c++17','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',
         '-fno-exceptions','-fno-rtti','-nostdlib++',str(HERE/'g4_fast_helpers_v1.cpp'),'-o',str(dll)]
    start=time.monotonic();r=subprocess.run(cmd,capture_output=True,timeout=600,env=dict(os.environ),cwd=folder)
    log=folder/'compile.log';log.write_bytes(r.stdout+r.stderr)
    write_new(EVIDENCE/(a.tag+'_compile_receipt.json'),dict(utc=utc(),actual_exit_code=r.returncode,command=cmd,
        elapsed_s=time.monotonic()-start,dll=str(dll),dll_sha256=sha(dll) if dll.exists() else None,
        log=str(log),log_sha256=sha(log),generated=files,source_files=source_hashes(),
        optimizations=['precomputed current powers per field evaluation','one sin/cos per unique harmonic',
                       'native nominal full-torque inverse','native nominal PI and direct current callback'],
        physical_dt_or_substeps_changed=False,domain_checks_removed=False,actual_state_clamping_added=False,
        environment={k:os.environ.get(k) for k in ['TEMP','TMP','PYTHONPYCACHEPREFIX','MPLCONFIGDIR','XDG_CACHE_HOME',
                                                'NUMBA_CACHE_DIR','ZIG_GLOBAL_CACHE_DIR','ZIG_LOCAL_CACHE_DIR']},formal_G4_tasks=0))
    print('FAST_BACKEND_COMPILE',r.returncode,dll,flush=True)
    if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace'))
    guard()
