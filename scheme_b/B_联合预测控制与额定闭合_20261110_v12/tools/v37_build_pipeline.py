from v37_validation_common import *
verify_policy();cal=read(E36/'calibration_frozen.json')
assert cal['policy_sha256']==sha(E36/'frozen_policy.json')
header=D36/'native/v37_monitor_coefficients.h';assert not header.exists()
matrix=lambda m:'{'+','.join('{'+','.join(repr(float(v)) for v in row)+'}' for row in m)+'}'
header.write_text('#ifndef G1_V37_MONITOR_H\n#define G1_V37_MONITOR_H\nstatic const double V37_NARROW[2][5]='+matrix(cal['narrow_radius_Nm'])+';\nstatic const double B10_MIN[2][10]='+matrix(cal['domain_min'])+';\nstatic const double B10_MAX[2][10]='+matrix(cal['domain_max'])+';\n#endif\n',encoding='utf-8')
text=(ROOT/'csim/round_20261112_pipeline.c').read_text(encoding='utf-8')
text=text.replace('../runtime/controller_shorter_delay.c','../runtime/controller_v37.c').replace('../native/round_20261112_monitor.h','../native/v37_monitor_coefficients.h')
text=text.replace('B10_GAMMA*mt','V37_NARROW[context][j]').replace('B38OUT01','B41OUT01').replace('ROUND_PIPELINE_DONE','G1_V37_PIPELINE_DONE')
source=D36/'csim/v37_pipeline.c';source.write_text(text,encoding='utf-8')
exe=W36/'build/v37_pipeline.exe';assert not exe.exists()
compiler=read(OLD/'evidence/native_compiler.json')['compiler']
flags=VALIDATION['build']['flags'];cmd=[compiler,'cc','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off',*flags,'-I',str(D36/'runtime'),str(source),'-o',str(exe)]
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W36/'build/cache_pipeline'))
p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(E36/'pipeline_compile.log').write_bytes(p.stdout+p.stderr);assert p.returncode==0,p.stderr.decode(errors='replace')
paths=[source,header,*[Path(q['path']) for q in read(E36/'frozen_policy.json')['source_files']]]
write(E36/'pipeline_frozen.json',dict(utc=utc(),status='FULL_PIPELINE_FROZEN_BEFORE_INDEPENDENT_OUTCOMES',
      policy=POLICY,exe=str(exe),sha256=sha(exe),command=cmd,actual_exit_code=0,magic='B41OUT01',
      calibration_sha256=sha(E36/'calibration_frozen.json'),policy_sha256=sha(E36/'frozen_policy.json'),
      narrow_radius_Nm=cal['narrow_radius_Nm'],domain_min=cal['domain_min'],domain_max=cal['domain_max'],
      actor_unchanged=True,diagnostic_intervals_never_feed_actor=True,files=[dict(path=str(p),sha256=sha(p)) for p in dict.fromkeys(paths)],
      cyclic_timer='Actor+all predictions+complementary monitor+outer/narrow intervals+10 domain flags+10 current PI+RK4+volatile output consumption',
      initialization_IO_configuration_allocation_outside_cyclic_period=True,all_first_cycles_included=True,hardware_WCET=False))
reader=(ROOT/'tools/round_20261112_pipeline_binary_v2.py').read_text(encoding='utf-8').replace('B38OUT01','B41OUT01')
(ROOT/'tools/v37_pipeline_binary.py').write_text(reader,encoding='utf-8')
import independent_validation
wrappers=[ROOT/'tools/v37_run_cohort.py',ROOT/'tools/v37_validation_common.py',V10/'tools/control_metrics.py',OLD/'tools/evaluate_gates.py',Path(independent_validation.__file__),ROOT/'tools/v36_binary.py',ROOT/'tools/early_refined_binary.py']
write(E36/'validation_evaluator_frozen.json',dict(utc=utc(),before_independent_outcomes=True,
      files=[dict(path=str(p),sha256=sha(p)) for p in wrappers],source_seed_exporter_sha256=sha(ROOT/'src/+g1v37/export_inputs.m')))
progress('FULL_PIPELINE_AND_EVALUATOR_FROZEN',exe=str(exe),magic='B41OUT01')
