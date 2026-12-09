from common import *
import ctypes,subprocess,os,numpy as np
from scipy.optimize import minimize,LinearConstraint
compiler=read(OLD/'evidence/native_compiler.json');assert sha(compiler['compiler'])==compiler['exe_sha256'];dll=WORK/'build/qp5_feasible_test.dll';assert not dll.exists()
write(ROOT/'config/qp5_feasible_test_protocol.json',dict(utc=utc(),cases=200,seed=3412001,general_cases=120,structured_peak_cases=80,reference='SciPySLSQP; predeclared trust-constr if reference does not converge',primal_limit=2e-10,stationarity_limit=1e-7,objective_gap_limit=2e-6,no_motor_or_control_statistical_units=True))
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/qp5_cache'))
p=subprocess.run([compiler['compiler'],'cc','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',str(ROOT/'tests/qp5_feasible_export.c'),'-o',str(dll)],capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace')
lib=ctypes.CDLL(str(dll));fn=lib.test_qp5;ptr=ctypes.POINTER(ctypes.c_double);ip=ctypes.POINTER(ctypes.c_int);fn.argtypes=[ptr,ptr,ptr,ptr,ctypes.c_int,ptr,ptr,ptr,ip,ip,ptr,ptr];fn.restype=ctypes.c_int
rng=np.random.default_rng(3412001);rows=[]
for case in range(200):
 if case<120:
  R=rng.normal(size=(5,5));H=R.T@R+.1*np.eye(5);g=rng.normal(size=5);x0=rng.uniform(-.8,.8,5)
  if case%7==0:x0[case%5]=1
  A=np.vstack([np.eye(5),-np.eye(5),rng.normal(size=(20,5))]);b=np.r_[np.ones(10),A[10:]@x0+rng.uniform(.01,1,20)]
  if case%5==0:A=np.r_[A,A[0:1]];b=np.r_[b,b[0]]
 else:
  u0=rng.uniform(-.7,.7,3);d0=0;C=rng.normal(size=(15,4))*.3;offset=rng.normal(size=15)*.5;z0=float(max(abs(offset+C[:,:3]@u0)))
  x0=np.r_[u0,0,z0];H=np.diag([.01,.01,.01,.002,1e-6]);g=np.r_[-.01*u0,0,1.]
  A=[];b=[]
  for i in range(4):
   v=np.zeros(5);v[i]=1;A.extend([v,-v]);b.extend([1,1])
  for i in range(15):
   for sign in [-1,1]:A.append(np.r_[sign*C[i],-1]);b.append(-sign*offset[i])
  for i in range(8):
   v=np.r_[rng.normal(size=4),0];A.extend([v,-v]);value=float(v@x0);b.extend([abs(value)+.01,abs(value)+.01])
  A=np.array(A);b=np.array(b)
 norms=np.linalg.norm(A,axis=1);A=np.ascontiguousarray(A/norms[:,None]);b=np.ascontiguousarray(b/norms);H=np.ascontiguousarray(H);g=np.ascontiguousarray(g);x0=np.ascontiguousarray(x0)
 x=np.zeros(5);dual=np.zeros(len(b));it=ctypes.c_int();na=ctypes.c_int();pr=ctypes.c_double();st=ctypes.c_double()
 code=fn(H.ctypes.data_as(ptr),g.ctypes.data_as(ptr),A.ctypes.data_as(ptr),b.ctypes.data_as(ptr),len(b),x0.ctypes.data_as(ptr),x.ctypes.data_as(ptr),dual.ctypes.data_as(ptr),ctypes.byref(it),ctypes.byref(na),ctypes.byref(pr),ctypes.byref(st))
 def fun(v):return .5*v@H@v+g@v
 def jac(v):return H@v+g
 ref=minimize(fun,x0,jac=jac,method='SLSQP',constraints=[dict(type='ineq',fun=lambda v:b-A@v,jac=lambda v:-A)],options=dict(ftol=1e-12,maxiter=1000))
 used='SLSQP'
 if not ref.success:
  ref=minimize(fun,x0,jac=jac,hess=lambda v:H,method='trust-constr',constraints=[LinearConstraint(A,-np.inf,b)],options=dict(gtol=1e-11,xtol=1e-12,maxiter=1500));used='trust-constr'
 feasible=float(np.max(A@x-b));station=float(np.max(abs(H@x+g+A.T@dual)));comp=float(np.max(abs(dual*(A@x-b))));gap=float(fun(x)-fun(ref.x))
 row=dict(case=case,code=code,iterations=it.value,active=na.value,primal=feasible,stationarity=station,complementarity=comp,objective_gap=gap,reference_success=bool(ref.success),reference_method=used);rows.append(row)
 if not(code==1 and ref.success and feasible<=2e-10 and station<=1e-7 and dual.min()>=-1e-10 and comp<=1e-7 and abs(gap)<=2e-6):
  write(ROOT/'reports/qp5_feasible_failed_case.json',dict(row=row,H=H.tolist(),g=g.tolist(),A=A.tolist(),b=b.tolist(),x0=x0.tolist(),x=x.tolist(),dual=dual.tolist(),reference=ref.x.tolist(),reference_message=str(ref.message)));raise AssertionError(row)
 if (case+1)%25==0:print('QP5_VALIDATED '+str(case+1)+'/200',flush=True)
write(ROOT/'reports/qp5_feasible_independent_validation.json',dict(status='PASS200_INDEPENDENT_CONVEX_QP_COMPARISONS_AND_KKT',utc=utc(),cases=200,maximum_iterations=max(r['iterations'] for r in rows),maximum_primal=max(r['primal'] for r in rows),maximum_stationarity=max(r['stationarity'] for r in rows),maximum_objective_gap=max(abs(r['objective_gap']) for r in rows),rows=rows,header_sha256=sha(ROOT/'native/qp5_feasible.h'),new_control_statistical_units=0))
print('QP5_ALL200_PASS',flush=True)
