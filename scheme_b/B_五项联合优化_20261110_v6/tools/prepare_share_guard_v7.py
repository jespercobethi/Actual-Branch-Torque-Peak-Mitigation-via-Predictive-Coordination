from common import *
import subprocess,os,ast
assert read(ROOT/'reports/control_extension_decisions.json')['selected_for_next_calibration'] is None
protocol=dict(status='V7_DECLARED_BEFORE_ANY_V7_OUTPUT',utc=utc(),reason='V6maximizes nominal peak relief but full96 exposes capacity-share harm; preserve that complete negative result',
 method='Keep fixed-total minimax direction; cap interpolation by an explicit quadratic bound on the five-node nominal capacity-share RMS relative to the simultaneously computed original allocation',
 relative_RMS_allowances=[0,.02,.05],maximum_blends=[.6,.75],complementary_initialization_weight=0,
 maximum_pilot_changed_trajectories=36,maximum_extension_changed_trajectories=576,
 original_raw_task_resource_and_all_acceptance_thresholds_unchanged=True,online_offline_baseline_trajectories_forbidden=True,
 shadow_allocation='Original allocator evaluated on CURRENT candidate measurements/state only, not baseline counterfactual true trajectory',
 independent_control_seeds_still_locked=dict(calibration=3396100,primary=3396200,stress=3396300),
 new_interval80_not_used_in_control_development=True,selection='Same six-case per-task screen then observed16stress+80primary jointly, no more tuning',
 nominal_share_guard_not_physical_share_guarantee=True)
write(ROOT/'config/share_guard_v7_protocol.json',protocol)
source=(ROOT/'native/minimax_controller.c').read_text(encoding='utf-8').replace('#include "minimax_peak.h"','#include "minimax_peak.h"\n#include "share_fraction.h"\n#ifndef V7_SHARE_ALLOW\n#define V7_SHARE_ALLOW 0\n#endif')
anchor='   for(i=0;i<3;i++)chosen.U[i]=(1-V6_BLEND)*chosen.U[i]+V6_BLEND*candidate[i];';assert source.count(anchor)==1
replacement='''
   double residual[15],direction[15],guardBlend=V6_BLEND;
   for(j=0;j<5;j++){
    double oldTorque[3],change[3],sumOld=0,sumChange=0;
    for(i=0;i<3;i++){
     oldTorque[i]=va[3*j+i];change[i]=0;
     for(int k=0;k<3;k++){oldTorque[i]+=model[360+9*j+i+3*k]*chosen.U[k];change[i]+=model[360+9*j+i+3*k]*(candidate[k]-chosen.U[k]);}
     sumOld+=oldTorque[i];sumChange+=change[i];
    }
    for(i=0;i<3;i++){residual[3*j+i]=(oldTorque[i]-chosen.rho[i]*sumOld)/p[PG_SCALE];direction[3*j+i]=(change[i]-chosen.rho[i]*sumChange)/p[PG_SCALE];}
   }
   guardBlend=v7_share_fraction(residual,direction,15,V7_SHARE_ALLOW,V6_BLEND);
   for(i=0;i<3;i++)chosen.U[i]=(1-guardBlend)*chosen.U[i]+guardBlend*candidate[i];
'''
source=source.replace(anchor,replacement);target=ROOT/'native/share_guard_controller.c';assert not target.exists();target.write_text(source,encoding='utf-8')
runtime=(ROOT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/share_guard_controller.c');(ROOT/'runtime/controller_share_guard.c').write_text(runtime,encoding='utf-8')
sim=(ROOT/'csim/closed_loop_simulator_verified.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_share_guard.c');(ROOT/'csim/share_guard_simulator.c').write_text(sim,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/zig_cache_share'))
builds=[dict(name='zero',eta=0,gain=0,exe=str(WORK/'build/zero.exe'),sha256=sha(WORK/'build/zero.exe'),actual_exit_code=0)]
for allowance in protocol['relative_RMS_allowances']:
 for gain in protocol['maximum_blends']:
  name=f'share_e{round(100*allowance):02}_g{round(100*gain)}';exe=WORK/'build'/(name+'.exe');assert not exe.exists()
  cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV6_BLEND={gain}',f'-DV7_SHARE_ALLOW={allowance}','-I',str(ROOT/'runtime'),str(ROOT/'csim/share_guard_simulator.c'),'-o',str(exe)]
  p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace')
  builds.append(dict(name=name,eta=0,gain=gain,share_allowance=allowance,exe=str(exe),sha256=sha(exe),actual_exit_code=0,command=cmd));print('BUILT '+name,flush=True)
write(ROOT/'evidence/share_v7_build.json',dict(utc=utc(),builds=builds))
files=[ROOT/'native/share_guard_controller.c',ROOT/'native/share_fraction.h',ROOT/'native/minimax_peak.h',ROOT/'runtime/controller_share_guard.c',ROOT/'csim/share_guard_simulator.c',ROOT/'config/share_guard_v7_protocol.json']
write(ROOT/'evidence/share_v7_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in files],before_V7_outputs=True))
(WORK/'v7_pilot_outputs').mkdir()
pilot=(ROOT/'tools/run_control_pilot.py').read_text(encoding='utf-8').replace("evidence/control_build.json","evidence/share_v7_build.json").replace('evidence/control_source_freeze.json','evidence/share_v7_source_freeze.json').replace('outputs_development','v7_pilot_outputs').replace('reports/control_zero_gain_regression','reports/v7_control_zero_gain_regression').replace('evidence/pilot_inputs_freeze','evidence/v7_pilot_inputs_freeze').replace('evidence/pilot_progress','evidence/v7_pilot_progress').replace("('pilot_'+","('v7_pilot_'+").replace('reports/control_pilot_results','reports/v7_control_pilot_results').replace('reports/control_pilot_summary','reports/v7_control_pilot_summary')
ast.parse(pilot);(ROOT/'tools/run_share_pilot_v7.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_control_extension.py').read_text(encoding='utf-8').replace('evidence/control_build.json','evidence/share_v7_build.json').replace("('pilot_'+","('v7_pilot_'+").replace('assert len(builds)==4','assert 0<len(builds)<=6').replace('outputs_extension','v7_outputs_extension').replace('evidence/control_extension_freeze','evidence/v7_control_extension_freeze').replace('evidence/control_extension_progress','evidence/v7_control_extension_progress').replace('reports/control_extension_decisions','reports/v7_control_extension_decisions').replace('reports/control_extension_summary','reports/v7_control_extension_summary').replace('planned=384','planned=96*len(builds)').replace('ALL384_OBSERVED','ALL_ELIGIBLE_OBSERVED').replace("+'/384'","+'/'+str(96*len(builds))")
ast.parse(extension);(ROOT/'tools/run_share_extension_v7.py').write_text(extension,encoding='utf-8')
print('V7_PREPARED',flush=True)
