from common import *
import csv,subprocess,numpy as np
from scipy.io import loadmat
from early_refined_binary import output
build=read(ROOT/'evidence/window_cost_build.json');assert sha(build['exe'])==build['sha256'];folder=WORK/'baseline_equivalence';folder.mkdir(exist_ok=False);rows=[]
for stage,n,prefix in [('stress',16,'S'),('validation',80,'V')]:
 for i in range(1,n+1):
  case=f'{prefix}{i:03d}';source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');target=folder/(case+'.bin');p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();a=output(target);oldpath=G1/'results'/stage/(case+'__window_cost.mat');r=loadmat(oldpath,simplify_cells=True)['r']
  differences={k:float(np.max(np.abs(a[k]-np.asarray(r[k])))) for k in ['x','tau','Te']};differences['iq_applied']=float(np.max(abs(a['iq_applied']-r['iq_ref'])));differences['Ud']=float(np.max(abs(a['voltage'][:,[0,2,4]]-r['Ud'])));differences['Uq']=float(np.max(abs(a['voltage'][:,[1,3,5]]-r['Uq'])));
  passed=all(differences[k]<=v for k,v in dict(x=1e-7,tau=.001,Te=1e-6,iq_applied=1e-6,Ud=1e-7,Uq=1e-7).items());rows.append(dict(case=case,actual_exit_code=p.returncode,pass_equivalence=passed,maximum_difference=differences,original_MAT_sha256=sha(oldpath),output=str(target),output_sha256=sha(target)))
  write(ROOT/'evidence/baseline_equivalence_progress.json',dict(completed=len(rows),planned=96,last_case=case,last_pass=passed));assert passed,rows[-1];print('BASELINE_EQUIVALENT '+case,flush=True)
write(ROOT/'reports/window_cost_equivalence96.json',dict(status='PASS_ORIGINAL96_WINDOW_COST_NUMERICAL_EQUIVALENCE',utc=utc(),cases=rows,all_pass=all(q['pass_equivalence'] for q in rows),new_control_units=0,maximum_tolerances=dict(x=1e-7,tau_Nm=.001,Te_Nm=1e-6,iq_A=1e-6,voltage_V=1e-7),source_build_sha256=sha(ROOT/'evidence/window_cost_build.json')))
