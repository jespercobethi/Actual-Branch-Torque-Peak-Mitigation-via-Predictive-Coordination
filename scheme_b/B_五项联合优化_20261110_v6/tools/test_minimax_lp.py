from common import *
import subprocess,os,ctypes,numpy as np
from scipy.optimize import linprog
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];dll=WORK/'build/minimax_test.dll';assert not dll.exists()
cmd=[compiler,'cc','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',str(ROOT/'tests/minimax_test_export.c'),'-o',str(dll)]
p=subprocess.run(cmd,capture_output=True,timeout=120);assert p.returncode==0,p.stderr.decode(errors='replace')
library=ctypes.CDLL(str(dll));f=library.test_minimax;ptr=ctypes.POINTER(ctypes.c_double)
f.argtypes=[ptr,ptr,ctypes.c_double,ptr,ptr,ctypes.c_double,ptr,ptr,ptr];f.restype=ctypes.c_int
rng=np.random.default_rng(3406001);diff=[];bound=[];sumerr=[]
for k in range(200):
 lo=-rng.uniform(20000,80000,3);hi=rng.uniform(20000,80000,3);old=rng.uniform(lo,hi)
 if k%10==0:lo[0]=hi[0]=old[0]
 total=float(old.sum());at=rng.normal(0,70000,15);model=np.zeros(450);B=rng.normal(0,.35,(15,3))
 for j in range(5):model[360+9*j:369+9*j]=B[3*j:3*j+3].reshape(-1,order='F')
 out=np.zeros(3);peak=np.zeros(1);ok=f(*[a.ctypes.data_as(ptr) if isinstance(a,np.ndarray) else a for a in [lo,hi,total,at,model,100000.,old,out,peak]])
 assert ok==1,k
 ref=linprog([0,0,0,1],A_ub=np.vstack([np.column_stack([B,-np.ones(15)]),np.column_stack([-B,-np.ones(15)])]),b_ub=np.r_[-at,at],A_eq=[[1,1,1,0]],b_eq=[total],bounds=list(zip(lo,hi))+[(0,None)],method='highs')
 assert ref.success
 gap=float(np.max(abs(at+B@out))-ref.fun);diff.append(gap);bound.append(float(max((lo-out).max(),(out-hi).max())));sumerr.append(abs(out.sum()-total))
 assert -.001<=gap<=.1 and bound[-1]<1e-4 and sumerr[-1]<1e-4,(k,gap,bound[-1],sumerr[-1])
write(ROOT/'reports/minimax_independent_LP_test.json',dict(status='PASS_200_INDEPENDENT_SCIPY_HIGHS_COMPARISONS',seed=3406001,cases=200,maximum_peak_gap_Nm=max(diff),maximum_box_violation_Nm=max(bound),maximum_total_residual_Nm=max(sumerr),degenerate_box_cases=20,source_sha256=sha(ROOT/'native/minimax_peak.h')))
print('INDEPENDENT_LP_PASS max_gap_Nm='+str(max(diff)))
