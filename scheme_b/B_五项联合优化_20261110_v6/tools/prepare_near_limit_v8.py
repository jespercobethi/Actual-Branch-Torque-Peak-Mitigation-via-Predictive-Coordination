from common import *
import subprocess,os,ast
assert read(ROOT/'reports/v7_control_extension_decisions.json')['selected_for_next_calibration'] is None
protocol=dict(status='V8_DECLARED_BEFORE_ANY_V8_OUTPUT',utc=utc(),method='Use the same fixed-total minimax redistribution only when CURRENT observed branch-torque estimate enters a fixed near-limit band; retain the48000Nm future-prediction trigger too',
 estimator='Original causal momentum observer; no true torque, case labels, future input or baseline trajectory online',
 observed_torque_triggers_Nm=[60000,65000,70000],maximum_blends=[.6,.75,1.],complementary_initialization_weight=0,
 motivation='V6minimum-peak intervention also operates below critical actual load; V7all-horizon share barrier repairs secondary gates but sacrifices peak relief. V8tests whether near-limit gating avoids unnecessary redistribution without changing common-mode support.',
 maximum_pilot_changed_trajectories=54,maximum_extension_changed_trajectories=864,
 all_previous_negative_stages_closed_and_preserved=True,screening_and_selection='Same complete original per-task gates; only pilot-eligible candidates enter all observed96; both full primary and stress gates required before new calibration',
 original_gates_resources_task_information_unchanged=True,new_interval80_not_used_for_control=True,independent_seeds_still_locked=True)
write(ROOT/'config/near_limit_v8_protocol.json',protocol)
text=(ROOT/'native/minimax_controller.c').read_text(encoding='utf-8').replace('#include "minimax_peak.h"','#include "minimax_peak.h"\n#ifndef V8_TAU_TRIGGER\n#define V8_TAU_TRIGGER 0\n#endif')
anchor='if(v6_predicted_peak(va,model,chosen.U)>48000){';assert text.count(anchor)==1
text=text.replace(anchor,'if(v6_predicted_peak(va,model,chosen.U)>48000 && fmax(fmax(fabs(s[ST_TAU]),fabs(s[ST_TAU+1])),fabs(s[ST_TAU+2]))>=V8_TAU_TRIGGER){')
(ROOT/'native/near_limit_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_near_limit.c').write_text((ROOT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/near_limit_controller.c'),encoding='utf-8')
(ROOT/'csim/near_limit_simulator.c').write_text((ROOT/'csim/closed_loop_simulator_verified.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_near_limit.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/zig_cache_near'))
builds=[dict(name='zero',eta=0,gain=0,exe=str(WORK/'build/zero.exe'),sha256=sha(WORK/'build/zero.exe'),actual_exit_code=0)]
for threshold in protocol['observed_torque_triggers_Nm']:
 for gain in protocol['maximum_blends']:
  name=f'near_t{round(threshold/1000)}_g{round(100*gain)}';exe=WORK/'build'/(name+'.exe');assert not exe.exists()
  cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV6_BLEND={gain}',f'-DV8_TAU_TRIGGER={threshold}','-I',str(ROOT/'runtime'),str(ROOT/'csim/near_limit_simulator.c'),'-o',str(exe)]
  p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace')
  builds.append(dict(name=name,eta=0,gain=gain,torque_trigger_Nm=threshold,exe=str(exe),sha256=sha(exe),actual_exit_code=0,command=cmd));print('BUILT '+name,flush=True)
write(ROOT/'evidence/near_v8_build.json',dict(utc=utc(),builds=builds))
files=[ROOT/'native/near_limit_controller.c',ROOT/'native/minimax_peak.h',ROOT/'runtime/controller_near_limit.c',ROOT/'csim/near_limit_simulator.c',ROOT/'config/near_limit_v8_protocol.json']
write(ROOT/'evidence/near_v8_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in files],before_V8_outputs=True));(WORK/'v8_pilot_outputs').mkdir()
pilot=(ROOT/'tools/run_control_pilot.py').read_text(encoding='utf-8').replace('evidence/control_build.json','evidence/near_v8_build.json').replace('evidence/control_source_freeze.json','evidence/near_v8_source_freeze.json').replace('outputs_development','v8_pilot_outputs').replace('reports/control_zero_gain_regression','reports/v8_control_zero_gain_regression').replace('evidence/pilot_inputs_freeze','evidence/v8_pilot_inputs_freeze').replace('evidence/pilot_progress','evidence/v8_pilot_progress').replace("('pilot_'+","('v8_pilot_'+").replace('reports/control_pilot_results','reports/v8_control_pilot_results').replace('reports/control_pilot_summary','reports/v8_control_pilot_summary').replace('/37','/55')
ast.parse(pilot);(ROOT/'tools/run_near_pilot_v8.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_control_extension.py').read_text(encoding='utf-8').replace('evidence/control_build.json','evidence/near_v8_build.json').replace("('pilot_'+","('v8_pilot_'+").replace('assert len(builds)==4','assert 0<len(builds)<=9').replace('outputs_extension','v8_outputs_extension').replace('evidence/control_extension_freeze','evidence/v8_control_extension_freeze').replace('evidence/control_extension_progress','evidence/v8_control_extension_progress').replace('reports/control_extension_decisions','reports/v8_control_extension_decisions').replace('reports/control_extension_summary','reports/v8_control_extension_summary').replace('planned=384','planned=96*len(builds)').replace('ALL384_OBSERVED','ALL_ELIGIBLE_OBSERVED').replace("+'/384'","+'/'+str(96*len(builds))")
ast.parse(extension);(ROOT/'tools/run_near_extension_v8.py').write_text(extension,encoding='utf-8');print('V8_PREPARED')
