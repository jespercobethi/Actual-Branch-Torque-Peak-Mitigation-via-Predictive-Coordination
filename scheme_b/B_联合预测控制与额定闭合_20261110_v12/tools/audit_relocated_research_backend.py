from common import *
from storage_no_C import *
import subprocess,numpy as np
from credit_binary import output
cfg=storage_config();build=read(ROOT/'evidence/credit_build.json')['builds'][1];exe=relocated(build['exe']);assert sha(exe)==build['sha256'];W=output_path(Path(cfg['work_root'])/'post_migration_research_smoke');W.mkdir(exist_ok=False);case='S003';source=Path('E:/B_five_optimization_20261110_v6/inputs_observed96')/(case+'.bin');target=W/(case+'.bin')
p=subprocess.run([str(exe),str(source),str(target)],capture_output=True,timeout=180);assert p.returncode==0,p.stderr.decode();a=output(target);old=output(relocated(Path(read(ROOT/'evidence/credit_build.json')['work'])/'screen'/(case+'__'+build['name']+'.bin')))
keys=['x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','sampled_power','monitor','held_tau','held_current_check'];assert all(np.array_equal(a[k],old[k],equal_nan=True) for k in keys);keep=[i for i in range(a['packet'].shape[1]) if i!=74];assert np.array_equal(a['packet'][:,keep],old['packet'][:,keep],equal_nan=True)
report=read(ROOT/'reports/C盘实验目录迁移与清除_20261111.json');assert all(not Path(q).exists() for q in report['source_directories'])
write(ROOT/'reports/迁移后实验后端复核_20261111.json',dict(utc=utc(),status='PASS_RELOCATED_BACKEND_EXACT_PHYSICS_AND_ACTIONS',actual_exit_code=p.returncode,case=case,exe=str(exe),exe_sha256=sha(exe),output=str(target),all_physics_and_actions_exact=True,timing_excluded=True,C_sources_still_absent=True,new_statistical_control_units=0,policy_performance_not_promoted=True));print('RELOCATED_RESEARCH_BACKEND_PASS',flush=True)
