from v36_case_runner import *
frozen();assert read(P36/'screen_decision.json')['selected'] is None
assert not (P36/'refinement_decision.json').exists()
refine=dict(utc=utc(),before_outcomes=True,reason='Coarse search brackets peak/reversal tradeoff; refine internal recovery slack and earlier uniform derating activation without changing actual gates/resources',
           lookahead_s=.010,early_utilizations=[.60,.6125,.625],prediction_margins=[.00325,.0035,.00375,.004],
           selection='All screen gates first, then maximum minimum normalized slack; one initial full192 extension',
           screen_new_independent_units=0,case_rules_unchanged=True)
write(ROOT/'config/g1_v36_refinement_protocol.json',refine)
compiler=read(OLD/'evidence/native_compiler.json')['compiler'];env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W36/'build/cache_refine'))
builds=[]
for util in refine['early_utilizations']:
 for margin in refine['prediction_margins']:
  name=f'anticipate_u{int(util*10000)}_m{int(margin*100000)}';exe=W36/'build'/(name+'.exe')
  flags=[f'-DV17_UTIL={util}','-DV17_CHARGE=0','-DV11_LEAD=1','-DV6_BLEND=.75','-DV7_SHARE_ALLOW=.05','-DV6_FUSED=0','-DV18_REVERSE=.2','-DV18_RECOVERY=1',f'-DV21_MARGIN={margin}','-DV34_DELAY_SCALE=.9','-DV36_LOOKAHEAD_S=.010']
  cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',*flags,'-I',str(D36/'runtime'),str(D36/'csim/v36_simulator.c'),'-o',str(exe)]
  p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(E36/(name+'_compile.log')).write_bytes(p.stdout+p.stderr)
  assert p.returncode==0,p.stderr.decode(errors='replace')
  builds.append(dict(name=name,early_utilization=util,lookahead_s=.010,peak_prediction_margin=margin,exe=str(exe),sha256=sha(exe),flags=flags,command=cmd,actual_exit_code=0))
write(E36/'refinement_builds.json',dict(utc=utc(),before_outputs=True,builds=builds))
jobs=screen_jobs();assert len(jobs)==21;rows=[];receipts=[];decisions=[]
for build in builds:
 for job in jobs:
  row,receipt=run_case(build,job,'refine');rows.append(row);receipts.append(receipt)
 groups=decisions_for(rows,jobs,build['name']);qualified=all(q['development_or_validation_performance_pass'] for q in groups.values())
 d=dict(variant=build['name'],qualified=qualified,minimum_normalized_slack=minimum_slack(groups),groups=groups,build=build)
 decisions.append(d);write(P36/('refine_'+build['name']+'.json'),d)
 progress('REFINEMENT',variants_completed=len(decisions),variants_planned=len(builds),variant=build['name'],qualified=qualified,
          stress_reduction_pct=groups['r1_stress']['heavy_mean_peak_reduction_percent'],reverse_worsening_deg_s=groups['r1_stress']['worst']['reverse_speed_worsening_deg_s'])
 save_rows(P36/'refinement_metrics_partial.csv',rows);write(E36/'refinement_processes_partial.json',receipts)
eligible=[q for q in decisions if q['qualified']]
selected=max(eligible,key=lambda q:q['minimum_normalized_slack']) if eligible else None
frozen();save_rows(P36/'refinement_metrics.csv',rows)
write(P36/'refinement_decision.json',dict(utc=utc(),status='DEVELOPMENT_REFINEMENT_COMPLETE',decisions=decisions,selected=selected,new_independent_units=0,processes=receipts))
progress('REFINEMENT_COMPLETE',selected=None if selected is None else selected['variant'])
