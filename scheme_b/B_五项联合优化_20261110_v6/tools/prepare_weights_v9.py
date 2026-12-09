from common import *
import subprocess,os,ast
assert read(ROOT/'reports/v8_control_extension_decisions.json')['selected_for_next_calibration'] is None
protocol=dict(status='V9_FIXED_CONTROLLER_WEIGHT_GRID_BEFORE_RESULTS',utc=utc(),method='Retain original handoff structure and capacity-share QP; test common-loop bandwidth and relative-velocity damping weights',
 common_Wc_multipliers=[.8,1,1.2],relative_velocity_weight_multipliers=[2,4,8],
 changed_parameters=['PG_COMMON_WC','PG_VELOCITY_W'],unchanged_resources=['all motor and blade parameters','all current/voltage/capacity bounds','PI gains','slew bounds','original raw reference','noise and schedules','impulse-account limits'],
 no_new_online_information=True,not_claimed_as_new_algorithm=True,maximum_changed_pilot=54,maximum_changed_extension=864,
 pilot_and_full96_rules='Same unmodified complete per-task gates; no promotion before both formal primary and stress gates pass',
 new_interval80_not_used_for_control=True,independent_control_seed_bases_still_locked=True,finite_final_grid=True)
write(ROOT/'config/weights_v9_protocol.json',protocol)
text=(OLD/'native/handoff_controller_mex.c').read_text(encoding='utf-8')
text=text.replace('#define PI ', '#ifndef V9_WC\n#define V9_WC 1\n#endif\n#ifndef V9_VEL\n#define V9_VEL 1\n#endif\n#define PI ',1)
text=text.replace(' const double*y,*ref,*reported,*p,*model,*old;double *s,*d,*iq;',' const double*y,*ref,*reported,*p,*model,*old;double *s,*d,*iq;double tuned[PG_COUNT];',1)
anchor='p=mxGetPr(prhs[3]);model=mxGetPr(prhs[4]);';assert text.count(anchor)==1
text=text.replace(anchor,anchor+'for(i=0;i<PG_COUNT;i++)tuned[i]=p[i];tuned[PG_COMMON_WC]*=V9_WC;tuned[PG_VELOCITY_W]*=V9_VEL;p=tuned;',1)
(ROOT/'native/tuned_weights_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_tuned_weights.c').write_text((ROOT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/tuned_weights_controller.c'),encoding='utf-8')
(ROOT/'csim/tuned_weights_simulator.c').write_text((ROOT/'csim/closed_loop_simulator_verified.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_tuned_weights.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/zig_cache_weights'))
builds=[dict(name='zero',eta=0,gain=0,exe=str(WORK/'build/zero.exe'),sha256=sha(WORK/'build/zero.exe'),actual_exit_code=0)]
for wc in protocol['common_Wc_multipliers']:
 for vel in protocol['relative_velocity_weight_multipliers']:
  name=f'weights_wc{round(100*wc)}_vel{vel}';exe=WORK/'build'/(name+'.exe');assert not exe.exists()
  cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV9_WC={wc}',f'-DV9_VEL={vel}','-I',str(ROOT/'runtime'),str(ROOT/'csim/tuned_weights_simulator.c'),'-o',str(exe)]
  p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace')
  builds.append(dict(name=name,eta=0,gain=0,common_Wc_multiplier=wc,relative_velocity_weight_multiplier=vel,exe=str(exe),sha256=sha(exe),actual_exit_code=0,command=cmd));print('BUILT '+name,flush=True)
write(ROOT/'evidence/weights_v9_build.json',dict(utc=utc(),builds=builds))
files=[ROOT/'native/tuned_weights_controller.c',ROOT/'runtime/controller_tuned_weights.c',ROOT/'csim/tuned_weights_simulator.c',ROOT/'config/weights_v9_protocol.json']
write(ROOT/'evidence/weights_v9_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in files],before_V9_outputs=True));(WORK/'v9_pilot_outputs').mkdir()
pilot=(ROOT/'tools/run_control_pilot.py').read_text(encoding='utf-8').replace('evidence/control_build.json','evidence/weights_v9_build.json').replace('evidence/control_source_freeze.json','evidence/weights_v9_source_freeze.json').replace('outputs_development','v9_pilot_outputs').replace('reports/control_zero_gain_regression','reports/v9_control_zero_gain_regression').replace('evidence/pilot_inputs_freeze','evidence/v9_pilot_inputs_freeze').replace('evidence/pilot_progress','evidence/v9_pilot_progress').replace("('pilot_'+","('v9_pilot_'+").replace('reports/control_pilot_results','reports/v9_control_pilot_results').replace('reports/control_pilot_summary','reports/v9_control_pilot_summary').replace('/37','/55')
ast.parse(pilot);(ROOT/'tools/run_weights_pilot_v9.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_control_extension.py').read_text(encoding='utf-8').replace('evidence/control_build.json','evidence/weights_v9_build.json').replace("('pilot_'+","('v9_pilot_'+").replace('assert len(builds)==4','assert 0<len(builds)<=9').replace('outputs_extension','v9_outputs_extension').replace('evidence/control_extension_freeze','evidence/v9_control_extension_freeze').replace('evidence/control_extension_progress','evidence/v9_control_extension_progress').replace('reports/control_extension_decisions','reports/v9_control_extension_decisions').replace('reports/control_extension_summary','reports/v9_control_extension_summary').replace('planned=384','planned=96*len(builds)').replace('ALL384_OBSERVED','ALL_ELIGIBLE_OBSERVED').replace("+'/384'","+'/'+str(96*len(builds))")
ast.parse(extension);(ROOT/'tools/run_weights_extension_v9.py').write_text(extension,encoding='utf-8');print('V9_PREPARED')
