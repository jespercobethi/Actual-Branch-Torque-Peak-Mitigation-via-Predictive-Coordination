from common import *
import subprocess,numpy as np
from final_v25_binary import output
from recoverymargin_binary import output as previous
build=read(ROOT/'evidence/final_v25_build.json');folder=Path('D:/B_final_equivalence_20261111_v25_v3');folder.mkdir(exist_ok=False);rows=[]
for case in ['S001','S005','S009','S013','V039','V067']:
 target=folder/(case+'.bin');source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');p=subprocess.run([build['exe'],str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();a=output(target);old=previous(WORK/'recoverymargin_extension'/(case+'__recoverymargin_u625_m30.bin'));diff={key:float(np.nanmax(abs(a[key]-old[key]))) if a[key].size else 0. for key in ['x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','sampled_power','monitor','held_tau','held_current_check']};assert max(diff.values())==0,diff;assert all(np.array_equal(a[key],old[key],equal_nan=True) for key in diff)
 indices=[i for i in range(80) if i not in [17,74]];assert np.array_equal(a['packet'][:,indices],old['packet'][:,indices],equal_nan=True);assert a['packet'][:,17].max()<1e-4
 rows.append(dict(case=case,actual_exit_code=0,exact_physics_and_actions=True,maximum_differences=diff,maximum_executed_box_slew_violation_Nm=float(a['packet'][:,17].max()),source=str(target),sha256=sha(target)))
write(ROOT/'reports/final_v25_audit_equivalence_v3.json',dict(utc=utc(),status='PASS6_EXACT_DECISION_AND_PHYSICS_EQUIVALENCE',all_pass=True,rows=rows,source_build_sha256=sha(ROOT/'evidence/final_v25_build.json'),changed_outputs='Only measuredtimer and freshlyrecomputedconstraintresidual, no state/action/physicschange'))
