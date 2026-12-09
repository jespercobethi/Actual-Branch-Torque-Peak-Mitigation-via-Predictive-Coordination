from common import *
import ctypes,struct,numpy as np
from scipy.optimize import minimize,LinearConstraint
files=list((WORK/'pilot').glob('*.failedqp.bin'));assert len(files)==1;path=files[0]
with path.open('rb') as f:
 assert f.read(8)==b'Q5FAIL01';nc=struct.unpack('<I',f.read(4))[0];H=np.frombuffer(f.read(200),'<f8').copy().reshape(5,5);g=np.frombuffer(f.read(40),'<f8').copy();A=np.frombuffer(f.read(nc*40),'<f8').copy().reshape(nc,5);b=np.frombuffer(f.read(nc*8),'<f8').copy();x0=np.frombuffer(f.read(40),'<f8').copy();assert not f.read(1)
lib=ctypes.CDLL(str(WORK/'build/qp5_feasible_test.dll'));fn=lib.test_qp5;ptr=ctypes.POINTER(ctypes.c_double);ip=ctypes.POINTER(ctypes.c_int);fn.argtypes=[ptr,ptr,ptr,ptr,ctypes.c_int,ptr,ptr,ptr,ip,ip,ptr,ptr];fn.restype=ctypes.c_int
x=np.zeros(5);dual=np.zeros(nc);it=ctypes.c_int();active=ctypes.c_int();pr=ctypes.c_double();st=ctypes.c_double();code=fn(*[a.ctypes.data_as(ptr) for a in [H,g,A,b]],nc,x0.ctypes.data_as(ptr),x.ctypes.data_as(ptr),dual.ctypes.data_as(ptr),ctypes.byref(it),ctypes.byref(active),ctypes.byref(pr),ctypes.byref(st))
ref=minimize(lambda v:.5*v@H@v+g@v,x0,jac=lambda v:H@v+g,method='SLSQP',constraints=[dict(type='ineq',fun=lambda v:b-A@v,jac=lambda v:-A)],options=dict(maxiter=2000,ftol=1e-13))
violation=A@x-b;station=H@x+g+A.T@dual
report=dict(status='FAILED_STRUCTURED_QP_NUMERIC_DIAGNOSIS',file=str(path),code=code,iterations=it.value,active=active.value,C_primal=pr.value,C_stationarity=st.value,Python_primal=float(violation.max()),Python_stationarity=float(abs(station).max()),maximum_dual=float(dual.max()),active_rows=np.flatnonzero(dual>0).tolist(),worst_primal_rows=np.argsort(violation)[-8:].tolist(),violations=violation[np.argsort(violation)[-8:]].tolist(),solution=x.tolist(),initial=x0.tolist(),reference=ref.x.tolist(),reference_success=bool(ref.success),objective_gap=float(.5*x@H@x+g@x-(.5*ref.x@H@ref.x+g@ref.x)),reference_primal=float((A@ref.x-b).max()))
write(ROOT/'reports/failed_fixture_feasible_verification.json',report);print(json.dumps(report,indent=2),flush=True);assert code==1 and pr.value<=2e-10 and st.value<=1e-7 and abs(report['objective_gap'])<=2e-6
