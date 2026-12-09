from common import *
import subprocess,os
compiler=read(OLD/'evidence/native_compiler.json')
assert sha(compiler['compiler'])==compiler['exe_sha256']
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/zig_cache'))
source=(OLD/'native/handoff_controller_mex.c').read_text(encoding='utf-8')
source=source.replace('#define PI ', '#include "minimax_peak.h"\n#ifndef V6_BLEND\n#define V6_BLEND 0\n#endif\n#ifndef V6_FUSED\n#define V6_FUSED 0\n#endif\n#define PI ',1)
anchor=' alpha=fmax(0,1-fabs(request-undamped.T)'
assert source.count(anchor)==1
new='''
 if(V6_BLEND>0){
  double vx[11],va[15],vv[15],candidate[3],peak;for(i=0;i<11;i++)vx[i]=x0[i];
  for(i=0;i<3;i++)vx[i]+=V6_FUSED*(elastic[i]-s[ST_ELASTIC_LPF+i])/p[PG_K+i];
  prediction(model,vx,-J*zcmd,va,vv);
  if(v6_predicted_peak(va,model,chosen.U)>48000){
   double begin=seconds_now();
   if(!v6_minimax(chosen.lo,chosen.hi,chosen.T,va,model,p[PG_SCALE],chosen.U,candidate,&peak))mexErrMsgIdAndTxt("v6:Minimax","Polygon feasibility failed");
   for(i=0;i<3;i++)chosen.U[i]=(1-V6_BLEND)*chosen.U[i]+V6_BLEND*candidate[i];
   chosen.sumerr=fabs(g1_sum3(chosen.U)-chosen.T);chosen.bounderr=0;
   for(i=0;i<3;i++)chosen.bounderr=fmax(chosen.bounderr,fmax(chosen.lo[i]-chosen.U[i],chosen.U[i]-chosen.hi[i]));
   if(chosen.sumerr>1e-4||chosen.bounderr>1e-4)mexErrMsgIdAndTxt("v6:Residual","Resource constraints violated");
   prediction(model,x0,-J*zcmd,va,vv);
   for(j=0;j<5;j++)for(i=0;i<3;i++){double value=va[3*j+i];for(int k=0;k<3;k++)value+=model[360+9*j+i+3*k]*chosen.U[k];chosen.pred[3*j+i]=value;}
   solveTime+=seconds_now()-begin;
  }
 }
'''
source=source.replace(anchor,new+anchor)
target=ROOT/'native/minimax_controller.c';assert not target.exists();target.write_text(source,encoding='utf-8')
runtime=(OLD/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/handoff_controller_mex.c','../native/minimax_controller.c')
(ROOT/'runtime/controller_runtime.c').write_text(runtime,encoding='utf-8')
variants=[('zero',0,0)]+[(f'peak_f{eta}_g{int(gain*100)}',eta,gain) for eta in [0,1] for gain in [.25,.5,1.]]
builds=[]
for name,eta,gain in variants:
 exe=WORK/'build'/(name+'.exe');assert not exe.exists()
 cmd=[compiler['compiler'],'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV6_FUSED={eta}',f'-DV6_BLEND={gain}','-I',str(ROOT/'runtime'),str(ROOT/'csim/closed_loop_simulator_verified.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env)
 (ROOT/'logs'/('compile_'+name+'.log')).write_bytes(p.stdout+p.stderr)
 assert p.returncode==0,(name,p.stderr.decode(errors='replace'))
 builds.append(dict(name=name,eta=eta,gain=gain,exe=str(exe),sha256=sha(exe),actual_exit_code=p.returncode,command=cmd))
 print('BUILT '+name,flush=True)
write(ROOT/'evidence/control_build.json',dict(utc=utc(),builds=builds,compiler=compiler))
paths=[p for folder in ['native','runtime','csim'] for p in (ROOT/folder).glob('*') if p.is_file() and p.suffix in ['.h','.c']]
write(ROOT/'evidence/control_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],protocol_sha256=sha(ROOT/'config/v6_protocol.json'),before_any_V6_control_output=True))
