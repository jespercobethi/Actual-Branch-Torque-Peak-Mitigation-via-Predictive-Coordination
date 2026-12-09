from v36_case_runner import *
import shutil
assert read(P36/'full_development_v2_decision.json')['all_groups_pass'] is False
frozen();assert not (P36/'risk_guard_decision.json').exists()
native=D36/'native/v37_controller.c'
actor=(D36/'native/v36_controller.c').read_text(encoding='utf-8')
anchor='#define PI 3.1415926535897932384626433832795'
actor=actor.replace(anchor,'''#ifndef V37_RISK_START
#define V37_RISK_START .4
#endif
#ifndef V37_RISK_EXTRA
#define V37_RISK_EXTRA 0
#endif
#ifndef V37_RISK_WIDTH
#define V37_RISK_WIDTH .1
#endif
'''+anchor)
old='maximum*=1+V21_MARGIN;'
assert actor.count(old)==1
actor=actor.replace(old,'''/* Restore impulse headroom only during severe measured reversal risk.
      This does not change current/slew bounds, the impulse ledger or gates. */
   double reverseRisk=g1_clip((-conservativeSpeed/p[PG_MAX_RATE]-V37_RISK_START)/V37_RISK_WIDTH,0,1);
   maximum*=1+V21_MARGIN+V37_RISK_EXTRA*reverseRisk;''')
native.write_text(actor,encoding='utf-8')
runtime=(D36/'runtime/controller_v36.c').read_text(encoding='utf-8').replace('../native/v36_controller.c','../native/v37_controller.c')
(D36/'runtime/controller_v37.c').write_text(runtime,encoding='utf-8')
sim=(D36/'csim/v36_simulator.c').read_text(encoding='utf-8').replace('../runtime/controller_v36.c','../runtime/controller_v37.c')
(D36/'csim/v37_simulator.c').write_text(sim,encoding='utf-8')
spec=dict(utc=utc(),before_outcomes=True,base_peak_prediction_margin=.003,
          mechanism='Risk-dependent recovery guard slack, leaving low-risk peak shaping unchanged',
          risk_start_fractions=[.35,.4,.45],extra_prediction_margins=[.0005,.001],lookahead_seconds=[.005,.010],
          risk_width_fraction=.1,
          risk_equation='clip((-measured_speed-lookahead*min(causal_acceleration,0))/nominal_max_rate-risk_start,0,risk_width)/risk_width',
          all_actor_information_resources_and_original_gates_unchanged=True,
          development_groups='old stress16, observed round1 stress16, observed round1 primary5, old primary V039/V067',
          selection='Pass every screen group, then maximize minimum normalized gate margin; extend one selected variant to all192 observed tasks',
          new_independent_units=0,reserved_independent_data_still_locked=True)
write(ROOT/'config/g1_v37_risk_protocol.json',spec)
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W36/'build/cache_risk'))
builds=[]
for start in spec['risk_start_fractions']:
 for extra in spec['extra_prediction_margins']:
  for anticipation in spec['lookahead_seconds']:
   name=f'risk_s{int(start*100)}_e{int(extra*1000000)}_a{int(anticipation*1000)}';exe=W36/'build'/(name+'.exe')
   flags=['-DV17_UTIL=.625','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-DV18_REVERSE=.2','-DV18_RECOVERY=1','-DV21_MARGIN=.003','-DV34_DELAY_SCALE=.9',f'-DV36_LOOKAHEAD_S={anticipation}',f'-DV37_RISK_START={start}',f'-DV37_RISK_EXTRA={extra}','-DV37_RISK_WIDTH=.1']
   cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',*flags,'-I',str(D36/'runtime'),str(D36/'csim/v37_simulator.c'),'-o',str(exe)]
   p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(E36/(name+'_compile.log')).write_bytes(p.stdout+p.stderr)
   assert p.returncode==0,p.stderr.decode(errors='replace')
   builds.append(dict(name=name,risk_start=start,risk_extra=extra,lookahead_s=anticipation,exe=str(exe),sha256=sha(exe),flags=flags,command=cmd,actual_exit_code=0))
paths=[native,D36/'runtime/controller_v37.c',D36/'csim/v37_simulator.c',ROOT/'config/g1_v37_risk_protocol.json',ROOT/'tools/v36_case_runner.py',ROOT/'tools/v37_risk_guard_screen.py']
write(E36/'risk_builds_and_source_freeze.json',dict(utc=utc(),before_outputs=True,builds=builds,files=[dict(path=str(p),sha256=sha(p)) for p in paths]))
jobs=[j for j in jobs_all() if j['group'] in ['r1_stress','old_stress'] or
      j['group']=='r1_primary' and j['case'] in protocol()['screening_primary_cases'] or
      j['group']=='old_validation' and j['case'] in ['V039','V067']]
assert len(jobs)==39;rows=[];receipts=[];decisions=[]
for build in builds:
 for job in jobs:
  row,receipt=run_case(build,job,'risk_screen');rows.append(row);receipts.append(receipt)
 groups=decisions_for(rows,jobs,build['name']);qualified=all(q['development_or_validation_performance_pass'] for q in groups.values())
 d=dict(variant=build['name'],qualified=qualified,minimum_normalized_slack=minimum_slack(groups),groups=groups,build=build)
 decisions.append(d);write(P36/('risk_'+build['name']+'.json'),d)
 save_rows(P36/'risk_metrics_partial.csv',rows);write(E36/'risk_processes_partial.json',receipts)
 progress('RISK_GUARD_SCREEN',variants_done=len(decisions),planned=12,variant=build['name'],qualified=qualified,
          old_stress_gain=groups['old_stress']['heavy_mean_peak_reduction_percent'],
          r1_stress_gain=groups['r1_stress']['heavy_mean_peak_reduction_percent'],
          r1_reverse=groups['r1_stress']['worst']['reverse_speed_worsening_deg_s'])
eligible=[q for q in decisions if q['qualified']]
selected=max(eligible,key=lambda q:q['minimum_normalized_slack']) if eligible else None
save_rows(P36/'risk_metrics.csv',rows)
write(P36/'risk_guard_decision.json',dict(utc=utc(),status='RISK_GUARD_DEVELOPMENT_SCREEN_COMPLETE',decisions=decisions,selected=selected,new_independent_units=0,processes=receipts))
progress('RISK_GUARD_SCREEN_COMPLETE',selected=None if selected is None else selected['variant'])
