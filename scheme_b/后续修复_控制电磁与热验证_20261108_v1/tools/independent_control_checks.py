from pathlib import Path
import json,numpy as np
from scipy.io import loadmat
from scipy.optimize import linprog
ROOT=Path(__file__).resolve().parents[1]
z=loadmat(ROOT/'evidence/allocator_independent_inputs.mat',simplify_cells=True)
G=np.eye(3);at=np.array([100,50,0.]);A=np.vstack([np.c_[G,-np.ones(3)],np.c_[-G,-np.ones(3)]])
r=linprog([0,0,0,1],A_ub=A,b_ub=np.r_[-at,at],A_eq=[[1,1,1,0]],b_eq=[150],bounds=[(0,100)]*3+[(0,None)],method='highs')
assert r.success
assert abs(max(abs(at+np.ravel(z['U'])))-r.fun)<1e-3
assert abs(sum(np.ravel(z['U']))-150)<1e-7
assert max(abs(np.ravel(z['V'])-50))<1e-3
assert max(abs(np.ravel(z['W'])-[10,20,30]))<1e-6
report=dict(status='PASS',independent_solver='SciPy HiGHS LP, separate from MATLAB dual-simplex and polygon QP',checks=4,known_optimum_Nm=float(r.fun))
(ROOT/'evidence/allocator_independent_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
