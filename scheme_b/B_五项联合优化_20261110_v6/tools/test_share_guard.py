from common import *
import numpy as np,ctypes,subprocess
from scipy.optimize import brentq
dll=WORK/'build/share_guard_test.dll';assert not dll.exists();compiler=read(OLD/'evidence/native_compiler.json')['compiler']
p=subprocess.run([compiler,'cc','-shared','-target','x86_64-windows-gnu','-O2',str(ROOT/'tests/share_guard_export.c'),'-o',str(dll)],capture_output=True,timeout=120);assert p.returncode==0,p.stderr.decode(errors='replace')
lib=ctypes.CDLL(str(dll));f=lib.test_share;ptr=ctypes.POINTER(ctypes.c_double);f.argtypes=[ptr,ptr,ctypes.c_int,ctypes.c_double,ctypes.c_double];f.restype=ctypes.c_double
rng=np.random.default_rng(3407001);maximum_difference=0.
for k in range(200):
 r=rng.normal(size=15);d=rng.normal(size=15);allow=[0,.02,.05][k%3];cap=[.6,.75][k%2]
 if k%10==0:d*=0
 if k%10==1:r*=0
 if k%10==2:d=-.3*r
 value=f(r.ctypes.data_as(ptr),d.ctypes.data_as(ptr),15,allow,cap)
 def cost(x):return np.sum((r+x*d)**2)-(1+allow)**2*np.sum(r**2)
 if cost(cap)<=1e-13:reference=cap
 else:
  minimum=np.clip(-r@d/max(d@d,1e-300),0,cap)
  reference=brentq(cost,minimum,cap,xtol=1e-14) if cost(minimum)<0 else minimum
 maximum_difference=max(maximum_difference,abs(value-reference));assert abs(value-reference)<1e-9 and cost(value)<1e-9
write(ROOT/'reports/share_guard_independent_scalar_test.json',dict(status='PASS_200_SCIPY_BRENT_ROOT_COMPARISONS',maximum_fraction_difference=maximum_difference,seed=3407001,source_sha256=sha(ROOT/'native/share_fraction.h')));print('SHARE_GUARD_TEST_PASS')
