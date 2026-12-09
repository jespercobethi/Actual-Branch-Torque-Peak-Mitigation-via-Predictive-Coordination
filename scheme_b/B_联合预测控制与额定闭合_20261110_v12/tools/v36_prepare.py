from v36_common import *
import shutil
assert not D36.exists() and not W36.exists() and not E36.exists() and not P36.exists()
for p in [D36/'native',D36/'runtime',D36/'csim',W36/'build',W36/'temporary',E36,P36]:p.mkdir(parents=True,exist_ok=False)
pause=read(ROOT/'config/experiment_pause_20261111.json');write(E36/'pause_before_resume.json',pause)
write(E36/'run_ledger_handoff_check.json',dict(utc=utc(),workflow='academic-research-suite experiment-agent run/validate',
 settled_task='G1 control repair',user_words='继续修复G1',authorization_source='Current user instruction supersedes completed-round pause and permits controller code fixes and required experiments',
 previous_round='round_20261112_r1',previous_gate_pass=False,old_raw_retired_by_user=1255,
 latest_data_intact=read(ROOT/'reports/latest_data_cleanup_integrity_20261112.json')['status'].startswith('PASS'),
 original_information_contract_maintained=True,previous_independent_data_now_development=True,
 no_participant_data=True,active_model_override_requested=False,subagents_spawned=0,C_project_writes=False))
candidates=[dict(name=f'anticipate_a{int(t*1000):02d}_m{int(m*10000):02d}',lookahead_s=t,peak_prediction_margin=m)
            for t in [.005,.010,.020] for m in [.003,.004]]
spec=dict(utc=utc(),before_new_outcomes=True,work=str(W36),
 mechanism='Use already available causal measured velocity-history acceleration to anticipate reversal in the existing credit/peak/share-constrained recovery allocator',
 trigger='speed_guard = measured_blade_speed + horizon*min(existing_measured_acceleration,0)',
 candidates=candidates,original_reference_resources_currentPI_ledger_and_gates_unchanged=True,
 actor_inputs_unchanged=['present measured sensor frame','present raw reference','received branch capacities','nominal parameters','own causal state'],
 prohibited_actor_inputs=['case identity','true plant parameters','future load or capacity','baseline counterfactual trajectory','validation seed'],
 screening_cohort='Previously observed round1 stress16 and primary V003,V007,V039,V059,V067; all are development',
 screening_primary_cases=['V003','V007','V039','V059','V067'],
 selection='Among candidates passing all screen stress and primary gates, maximize minimum normalized margin, then smaller anticipation horizon then smaller guard slack; at most one full development extension initially',
 full_development_groups=['original96 development tasks','previous round1 primary80 and stress16'],
 failed_candidates_keep='source,flags,input/output hashes,per-case metrics,gate failures; delete disposable dense outputs after successful parsing',
 independent_seed_bases_reserved=dict(calibration=3399100,primary=3399200,stress=3399300),
 independent_counts=dict(calibration=24,primary=80,stress=16),
 independent_not_generated_until_policy_frozen=True,independent_results_cannot_retune_same_policy=True,
 retained_output_budget_GiB=30,C_project_writes=False,default_main_switch_requires_full_G1_pass=True)
assert not (ROOT/'config/g1_v36_protocol.json').exists();write(ROOT/'config/g1_v36_protocol.json',spec)
for name in ['recovery_layout.h','handoff_layout.h','qp_core.h','minimax_peak.h','share_fraction.h','handoff_current_mex.c','monitor_mex.c']:
 shutil.copyfile(ROOT/'native'/name,D36/'native'/name)
shutil.copyfile(ROOT/'runtime/mex.h',D36/'runtime/mex.h')
actor=(ROOT/'native/shorter_delay_controller.c').read_text(encoding='utf-8')
anchor='#define PI 3.1415926535897932384626433832795'
assert actor.count(anchor)==1
actor=actor.replace(anchor,'#ifndef V36_LOOKAHEAD_S\n#define V36_LOOKAHEAD_S 0\n#endif\n'+anchor)
old='double wanted=V18_RECOVERY*g1_clip((-y[13]-V18_REVERSE*p[PG_MAX_RATE])/(.05*p[PG_MAX_RATE]),0,1);'
new='''/* Existing causal acceleration estimate; no future profile or true state. */
  double conservativeSpeed=y[13]+V36_LOOKAHEAD_S*fmin(accelEst,0.);
  double wanted=V18_RECOVERY*g1_clip((-conservativeSpeed-V18_REVERSE*p[PG_MAX_RATE])/(.05*p[PG_MAX_RATE]),0,1);'''
assert actor.count(old)==1;actor=actor.replace(old,new)
(D36/'native/v36_controller.c').write_text(actor,encoding='utf-8')
runtime=(ROOT/'runtime/controller_shorter_delay.c').read_text(encoding='utf-8').replace('../native/shorter_delay_controller.c','../native/v36_controller.c')
(D36/'runtime/controller_v36.c').write_text(runtime,encoding='utf-8')
sim=(ROOT/'csim/shorter_delay_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_shorter_delay.c','../runtime/controller_v36.c').replace('B37OUT01','B39OUT01')
(D36/'csim/v36_simulator.c').write_text(sim,encoding='utf-8')
reader=(ROOT/'tools/shortdelay_binary.py').read_text(encoding='utf-8').replace('B37OUT01','B39OUT01')
(ROOT/'tools/v36_binary.py').write_text(reader,encoding='utf-8')
compiler=read(OLD/'evidence/native_compiler.json')['compiler']
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W36/'build/cache'))
builds=[]
for item in [dict(name='guard_disabled_equiv',lookahead_s=0.,peak_prediction_margin=.003),*candidates]:
 storage_guard();exe=W36/'build'/(item['name']+'.exe')
 flags=['-DV17_UTIL=.625','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-DV18_REVERSE=.2','-DV18_RECOVERY=1',f'-DV21_MARGIN={item["peak_prediction_margin"]}','-DV34_DELAY_SCALE=.9',f'-DV36_LOOKAHEAD_S={item["lookahead_s"]}']
 cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',*flags,'-I',str(D36/'runtime'),str(D36/'csim/v36_simulator.c'),'-o',str(exe)]
 p=subprocess.run(cmd,capture_output=True,timeout=180,env=env)
 (E36/(item['name']+'_compile.log')).write_bytes(p.stdout+p.stderr)
 assert p.returncode==0,p.stderr.decode(errors='replace')
 builds.append(dict(**item,exe=str(exe),sha256=sha(exe),flags=flags,command=cmd,actual_exit_code=p.returncode));progress('BUILD',completed=len(builds),planned=7,name=item['name'])
write(E36/'builds.json',dict(utc=utc(),builds=builds))
paths=[p for p in D36.rglob('*') if p.is_file()]+[ROOT/'config/g1_v36_protocol.json',ROOT/'tools/v36_binary.py',V10/'tools/control_metrics.py',OLD/'tools/evaluate_gates.py']
write(E36/'source_freeze.json',dict(utc=utc(),before_outputs=True,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
pause.update(status='ACTIVE_BY_USER_G1_REPAIR',reason='User explicitly requested 继续修复G1 after cleanup',resume_request='继续修复G1',resume_utc=utc(),active_round=R36,
 new_development_calibration_validation_or_MATLAB_runs_authorized_while_paused=False,scope='Repair G1 under unchanged contract and gates; one frozen candidate per fresh independent cohort; D/E output only')
write(ROOT/'config/experiment_pause_20261111.json',pause)
progress('PREPARED_AND_AUTHORIZED_G1_REPAIR',candidates=len(candidates),all_outputs_D_E=True)
