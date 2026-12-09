from v37_validation_common import *
from scipy.io import savemat
verify_policy();assert read(P36/'acceptance_decision.json')['trajectory_joint_pass']
assert read(P36/'pipeline_equivalence.json')['all_physics_actions_and_new_diagnostics_pass']
folder=ROOT/'src/+g1v37';mex=W36/'build/g1_v37_actor_mex.mexw64';assert not mex.exists()
compiler=read(OLD/'evidence/native_compiler.json')['compiler']
libs=[Path('E:/matlab/extern/lib/win64/microsoft')/p for p in ['libmex.lib','libmx.lib']]
cmd=[compiler,'cc','-shared','-target','x86_64-windows-gnu','-O2','-fno-fast-math','-ffp-contract=off','-DMATLAB_MEX_FILE',*VALIDATION['build']['flags'],'-I','E:/matlab/extern/include',str(D36/'native/v37_controller.c'),*[str(p) for p in libs],'-o',str(mex)]
env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR='E:/B_G1_native_build_20261108_v2_hardened_v2/zig_global_cache',ZIG_LOCAL_CACHE_DIR=str(W36/'build/cache_mex'))
p=subprocess.run(cmd,capture_output=True,timeout=180,env=env);(E36/'mex_compile.log').write_bytes(p.stdout+p.stderr);assert p.returncode==0,p.stderr.decode(errors='replace')
cache=loadmat(W36/'inputs/K001_metadata.mat',simplify_cells=True)['cache'];cache={k:cache[k] for k in ['params','model','sensor_order']};cachefile=E36/'nominal_cache.mat';savemat(cachefile,dict(cache=cache),do_compression=True)
interface=dict(utc=utc(),before_replay=True,policy=POLICY,mex=str(mex),mex_sha256=sha(mex),mex_function='g1_v37_actor_mex',
              nominal_cache=str(cachefile),nominal_cache_sha256=sha(cachefile),actual_exit_code=0,compile_command=cmd,
              nominal_public_parameters_only=True,frame_tolerances=dict(iq_A=1e-6,diagnostics=1e-3),
              frame_tasks=[['S001','S005','S009'],['S013','V039','V067']],frame_actor_timing_not_full_stack_deadline=True)
write(E36/'matlab_interface_frozen.json',interface)
sha_source=(G1/'source_g0/matlab/+bweek4/sha256_file.m').read_text(encoding='utf-8');(folder/'sha256_file.m').write_text(sha_source,encoding='utf-8')
actor_reader=(ROOT/'src/+bround20261112/read_actor_output.m').read_text(encoding='utf-8').replace('B37OUT01','B39OUT01')
(folder/'read_actor_output.m').write_text(actor_reader,encoding='utf-8')
pipeline_reader=(ROOT/'src/+bround20261112/read_pipeline_output.m').read_text(encoding='utf-8').replace('B38OUT01','B41OUT01')
(folder/'read_pipeline_output.m').write_text(pipeline_reader,encoding='utf-8')
step=(ROOT/'src/+bround20261112/step.m').read_text(encoding='utf-8').replace('evidence/round_20261112_r1/',f'evidence/{R36}/').replace('bfinal.sha256_file','g1v37.sha256_file').replace('b_round20261112_mex','g1_v37_actor_mex')
(folder/'step.m').write_text(step,encoding='utf-8')
artifacts=[dict(case=q['case'],output=q['output'],sha256=q['sha256']) for q in read(P36/'acceptance_decision.json')['artifacts'] if q['variant']==POLICY]
assert len(artifacts)==96;write(E36/'mex_expected_frames.json',dict(utc=utc(),artifacts=artifacts,source='Frozen fresh acceptance actor outputs'))
test=(ROOT/'src/+bround20261112/test_mex_session_v3.m').read_text(encoding='utf-8')
test=test.replace('function test_mex_session_v3(session)','function test_mex_session(session)').replace('config/round_20261112_r1.json','config/g1_v37_validation_protocol.json').replace('evidence/round_20261112_r1/',f'evidence/{R36}/').replace('mex_expected_frames_v3.json','mex_expected_frames.json').replace('bfinal.sha256_file','g1v37.sha256_file').replace('bround20261112.','g1v37.').replace('E:/B_five_optimization_20261110_v6/inputs_observed96',str(W36/'inputs').replace('\\','/')).replace('mex_session%d_v3.json','mex_session%d.json')
(folder/'test_mex_session.m').write_text(test,encoding='utf-8')
full=(ROOT/'src/+bround20261112/run_full_session_v2.m').read_text(encoding='utf-8')
full=full.replace('function run_full_session_v2(session)','function run_full_session(session)').replace('config/round_20261112_r1.json','config/g1_v37_validation_protocol.json').replace('pipeline_equivalence_v2.json','pipeline_equivalence.json').replace('pipeline_equivalence_v2','pipeline').replace('bfinal.sha256_file','g1v37.sha256_file').replace('bround20261112.','g1v37.').replace('ROUND_PIPELINE_DONE','G1_V37_PIPELINE_DONE')
anchor=" rows{end+1}=struct('case_id',caseid"
assert full.count(anchor)==1
full=full.replace(anchor," output_sha256=g1v37.sha256_file(target);writematrix(a.period_ms,fullfile(folder,[caseid '_period_ms.csv']));assert(startsWith(target,'E:/'));delete(target);assert(~isfile(target));\n"+anchor)
full=full.replace("'all_fields_exact',true,","'all_fields_exact',true,'output_sha256',output_sha256,'dense_duplicate_removed',true,")
(folder/'run_full_session.m').write_text(full,encoding='utf-8')
for kind,func in [('mex','test_mex_session'),('full','run_full_session')]:
 for session in [1,2]:
  entry=ROOT/'tools'/f'v37_{kind}_session{session}_entry.m'
  entry.write_text("b4_settings=settings;\nroot=fileparts(fileparts(mfilename('fullpath')));addpath(fullfile(root,'src'));g1v37."+func+'('+str(session)+');\n',encoding='utf-8')
paths=[p for p in folder.glob('*.m')]+[ROOT/'tools'/f'v37_{kind}_session{s}_entry.m' for kind in ['mex','full'] for s in [1,2]]
write(E36/'matlab_sources_frozen.json',dict(utc=utc(),before_any_MATLAB_replay=True,files=[dict(path=str(q),sha256=sha(q)) for q in paths],duplicate_dense_full_replays_removed_but_per_period_times_and_SHA_retained=True))
progress('MATLAB_MEX_AND_FULL_FRONTEND_FROZEN',mex=str(mex))
