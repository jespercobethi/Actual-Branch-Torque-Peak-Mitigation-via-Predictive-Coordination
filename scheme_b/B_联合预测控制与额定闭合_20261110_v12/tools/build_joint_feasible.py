from common import *
import subprocess,os
assert read(ROOT/'evidence/test_qp5_feasible_process.json')['actual_exit_code']==0 and read(ROOT/'evidence/test_failed_fixture_feasible_process.json')['actual_exit_code']==0
(ROOT/'native/joint_mpc_feasible.h').write_text((ROOT/'native/joint_mpc.h').read_text(encoding='utf-8').replace('"qp5.h"','"qp5_feasible.h"'),encoding='utf-8')
(ROOT/'native/joint_controller_feasible.c').write_text((ROOT/'native/joint_controller.c').read_text(encoding='utf-8').replace('"joint_mpc.h"','"joint_mpc_feasible.h"'),encoding='utf-8')
(ROOT/'runtime/controller_joint_feasible.c').write_text((ROOT/'runtime/controller_joint.c').read_text(encoding='utf-8').replace('../native/joint_controller.c','../native/joint_controller_feasible.c'),encoding='utf-8')
(ROOT/'csim/joint_feasible_simulator.c').write_text((ROOT/'csim/joint_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_joint.c','../runtime/controller_joint_feasible.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_feasible'));builds=[]
for old in read(ROOT/'evidence/joint_build.json')['builds']:
 name=old['name'];exe=WORK/'build'/(name+'_feasible.exe');cmd=list(old['command']);cmd[cmd.index(str(ROOT/'csim/joint_simulator.c'))]=str(ROOT/'csim/joint_feasible_simulator.c');cmd[-1]=str(exe)
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(old,exe=str(exe),sha256=sha(exe),command=cmd));print('BUILT_FEASIBLE '+name,flush=True)
write(ROOT/'evidence/joint_feasible_build.json',dict(utc=utc(),builds=builds,policy_parameters_unchanged=True))
paths=[ROOT/'native'/p for p in ['joint_mpc_feasible.h','joint_controller_feasible.c','qp5_feasible.h','mpc_nominal.h','mpc_layout.h','handoff_layout.h','qp_core.h']]+[ROOT/'runtime/controller_joint_feasible.c',ROOT/'runtime/mex.h',ROOT/'csim/joint_feasible_simulator.c',ROOT/'config/v12_protocol.json']
write(ROOT/'evidence/joint_feasible_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_new_outputs=True));(WORK/'pilot_feasible').mkdir()
pilot=(ROOT/'tools/run_joint_pilot.py').read_text(encoding='utf-8').replace('joint_source_freeze.json','joint_feasible_source_freeze.json').replace('joint_build.json','joint_feasible_build.json').replace("WORK/'pilot'","WORK/'pilot_feasible'").replace('joint_pilot_progress.json','joint_feasible_pilot_progress.json').replace('joint_off_equivalence.json','joint_feasible_off_equivalence.json').replace("('pilot_'+","('feasible_pilot_'+").replace('joint_pilot_metrics.csv','joint_feasible_pilot_metrics.csv').replace('joint_pilot_decisions.json','joint_feasible_pilot_decisions.json')
pilot=pilot.replace("write(ROOT/'evidence/joint_feasible_pilot_progress.json',dict(completed=len(processes),planned=25,last=receipt));assert", "write(ROOT/'evidence/joint_feasible_pilot_progress.json',dict(completed=len(processes),planned=25,last=receipt));write(ROOT/'evidence/joint_feasible_processes_partial.json',processes);assert")
(ROOT/'tools/run_joint_feasible_pilot.py').write_text(pilot,encoding='utf-8');print('JOINT_FEASIBLE_REBUILD_FROZEN')
