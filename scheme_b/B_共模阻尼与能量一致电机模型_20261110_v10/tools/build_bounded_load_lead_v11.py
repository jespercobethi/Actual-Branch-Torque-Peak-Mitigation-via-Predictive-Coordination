from common import *
import subprocess,os,ast
assert read(ROOT/'reports/modal_extension_decisions.json')['selected_for_new_calibration'] is None
protocol=dict(status='V11_STRUCTURAL_LOAD_LEAD_DECLARED_BEFORE_RESULTS',utc=utc(),reason='Positive common damping reduced torsional motion but did not meet peak target on observed96; retain all rejected V10 candidates',
 formula='delta_total=activation*eta*(raw_blade_load-filtered_blade_load), before original total/impulse clipping',
 raw_load_source='Existing fused torque minus nominal blade inertia times causal measured acceleration minus nominal blade friction; already used by the original filtered estimator',
 lead_fractions=[.25,.5,1.],downstream_allocations=['original','fixed_share_e05_g75'],
 estimator_and_forecast='Filtered load retained as state estimate; high-pass residual is an action compensation, not asserted as a new true-load measurement',
 DC_compensation_zero=True,high_frequency_gain_bounded=True,maximum_changed_pilot=36,maximum_changed_extension=576,
 all_original_task_resource_information_and_gates_unchanged=True,no_new_independent_control_data_observed=True)
write(ROOT/'config/load_lead_v11_protocol.json',protocol)
text=(PARENT/'native/share_guard_controller.c').read_text(encoding='utf-8').replace('#define PI ', '#ifndef V11_LEAD\n#define V11_LEAD 0\n#endif\n#define PI ',1)
text=text.replace(' double compensationBlend;',' double leadTargetDelta=0;double compensationBlend;',1)
anchor='  shaped=g1_clip(shaped,loTotal,hiTotal);shaped=g1_clip(shaped,g1_sum3(base.lo),g1_sum3(base.hi));';assert text.count(anchor)==1
text=text.replace(anchor,'''  if(V11_LEAD>0){
   double oldTarget=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));
   shaped+=activation*V11_LEAD*(rawload-s[ST_LOAD_LPF]);
   shaped=g1_clip(g1_clip(shaped,loTotal,hiTotal),g1_sum3(base.lo),g1_sum3(base.hi));leadTargetDelta=shaped-oldTarget;
  }else{shaped=g1_clip(shaped,loTotal,hiTotal);shaped=g1_clip(shaped,g1_sum3(base.lo),g1_sum3(base.hi));}''')
anchor=' d[DG_COMP_BLEND]=compensationBlend;';assert text.count(anchor)==1;text=text.replace(anchor,' for(i=0;i<3;i++)d[DG_DAMPING+i]=leadTargetDelta*chosen.rho[i];\n'+anchor)
(ROOT/'native/load_lead_controller.c').write_text(text,encoding='utf-8')
(ROOT/'runtime/controller_lead.c').write_text((PARENT/'runtime/controller_runtime.c').read_text(encoding='utf-8').replace('../native/minimax_controller.c','../native/load_lead_controller.c'),encoding='utf-8')
(ROOT/'csim/lead_simulator.c').write_text((PARENT/'csim/fast_monitor_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_runtime.c','../runtime/controller_lead.c'),encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(WORK/'build/cache_lead'))
variants=[('zero_original',0,0),('zero_protected',0,.75)]+[(f'lead_f{round(eta*1000):03d}_p{int(blend>0)}',eta,blend) for blend in [0,.75] for eta in [.25,.5,1.]]
builds=[]
for name,eta,blend in variants:
 exe=WORK/'build'/(name+'_v11.exe');assert not exe.exists();cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',f'-DV11_LEAD={eta}',f'-DV6_BLEND={blend}','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-I',str(ROOT/'runtime'),str(ROOT/'csim/lead_simulator.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);assert p.returncode==0,p.stderr.decode(errors='replace');builds.append(dict(name=name,lead_fraction=eta,protected_minimax=bool(blend),exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0));print('BUILT '+name,flush=True)
write(ROOT/'evidence/lead_build.json',dict(utc=utc(),builds=builds))
paths=[ROOT/'native/load_lead_controller.c',ROOT/'native/minimax_peak.h',ROOT/'native/share_fraction.h',ROOT/'native/handoff_layout.h',ROOT/'native/qp_core.h',ROOT/'runtime/controller_lead.c',ROOT/'runtime/mex.h',ROOT/'csim/lead_simulator.c',ROOT/'config/load_lead_v11_protocol.json']
write(ROOT/'evidence/lead_source_freeze.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in paths],before_outputs=True));(WORK/'lead_pilot').mkdir();(WORK/'lead_extension').mkdir()
pilot=(ROOT/'tools/run_modal_pilot.py').read_text(encoding='utf-8').replace('modal_','lead_').replace("build['zeta']","build['lead_fraction']").replace("WORK/'pilot'","WORK/'lead_pilot'").replace("name+'_regression.json'","'lead_'+name+'_regression.json'").replace('planned=74','planned=38')
ast.parse(pilot);(ROOT/'tools/run_lead_pilot.py').write_text(pilot,encoding='utf-8')
extension=(ROOT/'tools/run_modal_extension.py').read_text(encoding='utf-8').replace('modal_','lead_').replace("WORK/'extension'","WORK/'lead_extension'")
extension=extension.replace('<=12','<=6');ast.parse(extension);(ROOT/'tools/run_lead_extension.py').write_text(extension,encoding='utf-8')
print('V11_LOAD_LEAD_PREPARED')
