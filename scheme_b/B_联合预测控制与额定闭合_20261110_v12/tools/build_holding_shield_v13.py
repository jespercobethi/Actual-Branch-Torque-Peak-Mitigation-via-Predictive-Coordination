from common import *
import subprocess,os
assert read(ROOT/'reports/joint_feasible_pilot_decisions.json')['decisions'] and not any(d['pilot_eligible'] for d in read(ROOT/'reports/joint_feasible_pilot_decisions.json')['decisions'])
plan=dict(status='V13_HOLDING_SHIELD_BEFORE_RESULTS',utc=utc(),motivation='All four two-move policies caused actual trajectory harm despite feasible nominal plans; test a held-current-action shield without a hypothetical later correction',
 first_action='Same original bounded-load-lead action as feasible anchor',future_common_increment_fixed_zero=True,nominal_speed_guard_deg_s=.005,position_guard_deg=.001,share_growths=[.02,.05],action_blends=[.25,.5,1.],
 blend='Convex interpolation from feasible original action to QPtarget; all nominal convex constraints and executed-resource constraints retained',
 maximum_changed_pilot=36,maximum_observed_extension=576,original_all_actual_metrics_and_thresholds_unchanged=True,new_independent_control_seeds_locked=True)
write(ROOT/'config/holding_v13_protocol.json',plan)
mpc=(ROOT/'native/joint_mpc_feasible.h').read_text(encoding='utf-8');anchor=' q->initial[4]=peak/scale+1e-9;';assert mpc.count(anchor)==1
mpc=mpc.replace(anchor,' memset(row,0,40);row[3]=1;mpc_add(q,row,0);row[3]=-1;mpc_add(q,row,0);\n'+anchor)
(ROOT/'native/joint_mpc_hold.h').write_text(mpc,encoding='utf-8')
actor=(ROOT/'native/joint_controller_feasible.c').read_text(encoding='utf-8').replace('"joint_mpc_feasible.h"','"joint_mpc_hold.h"')
actor=actor.replace('#define PI ','#ifndef V13_BLEND\n#define V13_BLEND 1\n#endif\n#define PI ',1)
anchor='    for(i=0;i<3;i++)chosen.U[i]=optimum[i]*p[PG_SCALE];';assert actor.count(anchor)==1
actor=actor.replace(anchor,'    for(i=0;i<5;i++)optimum[i]=q.initial[i]+V13_BLEND*(optimum[i]-q.initial[i]);\n'+anchor)
(ROOT/'native/holding_shield_controller.c').write_text(actor,encoding='utf-8')
(ROOT/'runtime/controller_holding.c').write_text((ROOT/'runtime/controller_joint_feasible.c').read_text(encoding='utf-8').replace('../native/joint_controller_feasible.c','../native/holding_shield_controller.c'),encoding='utf-8')
(ROOT/'csim/holding_shield_simulator.c').write_text((ROOT/'csim/joint_feasible_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_joint_feasible.c','../runtime/controller_holding.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_holding'));builds=[]
variants=[('joint_off',0,.02,1)]+[(f'hold_r{round(share*100):02d}_b{round(blend*100):03d}',1,share,blend) for share in [.02,.05] for blend in [.25,.5,1.]]
for name,enable,share,blend in variants:
 exe=WORK/'build'/(name+'_hold.exe');cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV12_JOINT={enable}','-DV12_SPEED_GUARD=.005',f'-DV12_SHARE_GROWTH={share}',f'-DV13_BLEND={blend}','-DV11_LEAD=1','-DV6_BLEND=0','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/holding_shield_simulator.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,enabled=enable,speed_guard_deg_s=.005,share_growth=share,action_blend=blend,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT_HOLD '+name,flush=True)
write(ROOT/'evidence/holding_build.json',dict(utc=utc(),builds=builds))
paths=[ROOT/'native'/n for n in ['holding_shield_controller.c','joint_mpc_hold.h','qp5_feasible.h','mpc_nominal.h','mpc_layout.h','qp_core.h','handoff_layout.h']]+[ROOT/'runtime/controller_holding.c',ROOT/'runtime/mex.h',ROOT/'csim/holding_shield_simulator.c',ROOT/'config/holding_v13_protocol.json']
write(ROOT/'evidence/holding_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_outputs=True));(WORK/'holding_pilot').mkdir()
pilot=(ROOT/'tools/run_joint_feasible_pilot.py').read_text(encoding='utf-8').replace('joint_feasible_source_freeze.json','holding_source_freeze.json').replace('joint_feasible_build.json','holding_build.json').replace("WORK/'pilot_feasible'","WORK/'holding_pilot'").replace('joint_feasible_pilot_progress','holding_pilot_progress').replace('joint_feasible_processes_partial','holding_processes_partial').replace('joint_feasible_off_equivalence','holding_off_equivalence').replace('feasible_pilot_','holding_pilot_').replace('joint_feasible_pilot_metrics','holding_pilot_metrics').replace('joint_feasible_pilot_decisions','holding_pilot_decisions').replace('planned=25','planned=37')
(ROOT/'tools/run_holding_pilot.py').write_text(pilot,encoding='utf-8')
print('HOLDING_SHIELD_FROZEN')
